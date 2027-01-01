"""The only actions the assistant can take.

Each tool is read-only, has validated arguments and works on one dataset that the server
chose. The model never writes SQL or Python and cannot name another dataset.
"""

import re
from datetime import date
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field, ValidationError

from app.services import analytics, insights, recommendations
from app.services.mapping import MEASURES
from app.services.narrative import Lang, describe_anomaly

Metric = Literal["revenue", "expenses", "profit", "units"]
Dimension = Literal["product", "category", "region", "branch", "department", "segment"]
Period = Literal["last_month", "last_3_months", "last_6_months", "last_12_months", "all"]
MONTHS = {"last_month": 1, "last_3_months": 3, "last_6_months": 6, "last_12_months": 12}


class NoArgs(BaseModel):
    pass


class KpiArgs(BaseModel):
    period: Period = "last_12_months"
    filters: dict[Dimension, str] = Field(default={}, description="Exact label per dimension")


class CompareArgs(KpiArgs):
    period: Period = "last_month"
    metric: Metric = "revenue"
    compare: Literal["previous_period", "previous_year"] = "previous_period"


class RankArgs(KpiArgs):
    dimension: Dimension
    metric: Literal["revenue", "expenses", "profit", "units", "margin"] = "revenue"
    order: Literal["highest", "lowest"] = "highest"


class AnomalyArgs(BaseModel):
    period: Period = "all"


class ForecastArgs(BaseModel):
    metric: Metric = "revenue"
    horizon: Literal[30, 60, 90] = 90


class ChartArgs(KpiArgs):
    metric: Metric = "revenue"
    dimension: Dimension | None = Field(default=None, description="Empty for a monthly trend")


TOOLS: dict[str, tuple[type[BaseModel], str]] = {
    "get_dataset_summary": (NoArgs, "What the dataset contains: rows, dates, metrics, groups"),
    "calculate_kpis": (KpiArgs, "Totals and growth for a period"),
    "rank_groups": (RankArgs, "Best or weakest products, regions, branches and so on"),
    "compare_periods": (CompareArgs, "What changed against an earlier period, and where"),
    "detect_anomalies": (AnomalyArgs, "Unusual transactions, weeks and persistent extra costs"),
    "forecast_metrics": (ForecastArgs, "Forecast for the next 30, 60 or 90 days"),
    "generate_chart": (ChartArgs, "A monthly trend or a comparison of groups"),
    "generate_business_report": (NoArgs, "Risks, opportunities and recommendations"),
}


def clean_label(value: str, limit: int = 60) -> str:
    """Labels come from uploaded files, so they are untrusted: one short line, no markup."""
    return re.sub(r"[\x00-\x1f<>{}`\[\]]+", " ", value).strip()[:limit]


class Toolbox:
    def __init__(self, work: pd.DataFrame, currency: str | None, lang: Lang):
        self.work, self.currency, self.lang = work, currency, lang

    def run(self, name: str, args: dict) -> dict:
        if name not in TOOLS:
            return {"error": "unknown_tool"}
        try:
            checked = TOOLS[name][0].model_validate(args)
        except ValidationError:
            return {"error": "invalid_arguments"}
        return getattr(self, f"_{name}")(checked)

    # --- helpers ---------------------------------------------------------------------

    def _range(self, period: str) -> tuple[date | None, date | None]:
        """ "Last month" means the newest complete month in the data, not today's calendar."""
        if period == "all" or "date" not in self.work or self.work["date"].isna().all():
            return None, None
        last = self.work["date"].max().normalize()
        end = last if last.is_month_end else last.replace(day=1) - pd.Timedelta(days=1)
        if end < self.work["date"].min():
            return None, None
        start = end.replace(day=1) - pd.DateOffset(months=MONTHS[period] - 1)
        return start.date(), end.date()

    def _analyse(self, args: KpiArgs, compare: str = "previous_period") -> dict:
        start, end = self._range(args.period)
        filters = {role: [value] for role, value in args.filters.items()}
        if compare == "previous_period" and args.period == "last_month" and start:
            # Whole month against whole month, although months differ in length.
            previous_end = pd.Timestamp(start) - pd.Timedelta(days=1)
            now = analytics.analyse_roles(self.work, start, end, filters, "none")
            before_start = previous_end.replace(day=1).date()
            first = self.work["date"].min().date()
            if before_start >= first:
                before = analytics.analyse_roles(
                    self.work, before_start, previous_end.date(), filters, "none"
                )
                old = {k["key"]: k["value"] for k in before["kpis"]}
                for k in now["kpis"]:
                    k["previous"] = old.get(k["key"])
                    if k["value"] is not None and k["previous"]:
                        gap = k["value"] - k["previous"]
                        k["change"] = gap if k["key"] == "margin" else gap / abs(k["previous"])
                now["comparison"] = before["period"]
                now["_before"] = before
            return now
        return analytics.analyse_roles(self.work, start, end, filters, compare)

    # --- tools -----------------------------------------------------------------------

    def _get_dataset_summary(self, _: NoArgs) -> dict:
        choices = analytics.options(self.work)
        return {
            "rows": len(self.work),
            "first_date": choices["date_min"],
            "last_date": choices["date_max"],
            "metrics": [m for m in MEASURES if m in self.work],
            "groups": {
                role: {"count": len(names), "examples": [clean_label(n) for n in names[:8]]}
                for role, names in choices["dimensions"].items()
            },
        }

    def _calculate_kpis(self, args: KpiArgs) -> dict:
        found = self._analyse(args)
        return {
            "period": found["period"],
            "comparison": found["comparison"],
            "filters": args.filters,
            "kpis": found["kpis"],
        }

    def _rank_groups(self, args: RankArgs) -> dict:
        if args.dimension not in self.work:
            return {"error": "dimension_missing", "dimension": args.dimension}
        needed = {"revenue", "profit"} if args.metric == "margin" else {args.metric}
        if not needed <= set(self.work.columns):
            return {"error": "metric_missing", "metric": args.metric}
        start, end = self._range(args.period)
        filters = {role: [value] for role, value in args.filters.items()}
        items = analytics.rank(self.work, args.dimension, args.metric, start, end, filters)
        items.sort(key=lambda i: i["value"], reverse=args.order == "highest")
        found = {
            "period": {"start": start.isoformat(), "end": end.isoformat()} if start else None,
            "dimension": args.dimension,
            "metric": args.metric,
            "order": args.order,
            "groups_compared": len(items),
            "items": [
                {"name": clean_label(i["label"]), "value": i["value"], "margin": i["margin"]}
                for i in items[:5]
            ],
        }
        return found | {"chart": self._bars(found["items"], args.metric, args.dimension)}

    def _compare_periods(self, args: CompareArgs) -> dict:
        if args.metric not in self.work:
            return {"error": "metric_missing", "metric": args.metric}
        found = self._analyse(args, args.compare)
        kpis = {k["key"]: k for k in found["kpis"]}
        result = {
            "metric": args.metric,
            "period": found["period"],
            "comparison": found["comparison"],
            "filters": args.filters,
            "kpis": found["kpis"],
            "drivers": [],
        }
        if not found["comparison"]:
            return result | {"error": "no_comparison_history"}
        total = kpis[args.metric]["value"], kpis[args.metric]["previous"]
        gap = (total[0] or 0) - (total[1] or 0)
        for role in ("region", "category", "product", "branch"):
            if role not in self.work or role in args.filters or not gap:
                continue
            filters = {r: [v] for r, v in args.filters.items()}
            sides = [
                {
                    i["label"]: i["value"]
                    for i in analytics.rank(
                        self.work,
                        role,
                        args.metric,
                        date.fromisoformat(p["start"]),
                        date.fromisoformat(p["end"]),
                        filters,
                    )
                }
                for p in (found["period"], found["comparison"])
            ]
            moves = {n: sides[0].get(n, 0) - sides[1].get(n, 0) for n in {*sides[0], *sides[1]}}
            name = (max if gap > 0 else min)(moves, key=moves.get, default=None)
            if name is not None and moves[name] * gap > 0:
                result["drivers"].append(
                    {
                        "dimension": role,
                        "name": clean_label(name),
                        "change": round(moves[name], 2),
                        "before": round(sides[1].get(name, 0), 2),
                        "after": round(sides[0].get(name, 0), 2),
                    }
                )
        return result

    def _detect_anomalies(self, args: AnomalyArgs) -> dict:
        found = insights.find_anomalies(self.work)
        start, end = self._range(args.period)
        items = found["items"]
        if start:
            items = [
                i
                for i in items
                if i["start"] and i["start"] <= end.isoformat() and i["end"] >= start.isoformat()
            ]
        items = sorted(items, key=lambda i: i["kind"] == "transaction")  # wide effects first
        described = [describe_anomaly(i, self.lang, self.currency) for i in items[:5]]
        return {
            "status": found["status"],
            "total": len(items),
            "high": sum(i["severity"] == "high" for i in items),
            "items": [
                {
                    "title": clean_label(d["title"]),
                    "severity": d["severity"],
                    "when": d["when"],
                    "facts": [clean_label(f, 200) for f in d["facts"][:2]],
                    "hypotheses": d["hypotheses"][:2],
                    "steps": d["steps"][:1],
                }
                for d in described
            ],
        }

    def _forecast_metrics(self, args: ForecastArgs) -> dict:
        found = insights.forecast_metric(self.work, args.metric, args.horizon)
        if found["status"] != "ok":
            return {"error": found["status"], "metric": args.metric, **found}
        best = found["scores"][found["model"]]
        return {
            "metric": args.metric,
            "horizon": args.horizon,
            "first_day": found["forecast"][0]["date"],
            "last_day": found["forecast"][-1]["date"],
            "total": found["total"],
            "model": found["model"],
            "test_mae_per_day": best["test_mae"],
            "baseline_mae_per_day": found["scores"]["baseline"]["test_mae"],
            "test_total_error": abs(best["test_total"] / found["test"]["actual_total"] - 1)
            if found["test"]["actual_total"]
            else None,
            "chart": {
                "type": "line",
                "metric": args.metric,
                "x": [p["date"] for p in found["forecast"]],
                "y": [p["value"] for p in found["forecast"]],
            },
        }

    def _generate_chart(self, args: ChartArgs) -> dict:
        if args.metric not in self.work:
            return {"error": "metric_missing", "metric": args.metric}
        if args.dimension:
            ranked = RankArgs(**args.model_dump())
            return self._rank_groups(ranked)
        monthly = self._analyse(args)["monthly"]
        if not monthly:
            return {"error": "no_dates"}
        points = [(m["month"], m[args.metric]) for m in monthly if m[args.metric] is not None]
        if not points:
            return {"error": "no_dates"}
        high, low = max(points, key=lambda p: p[1]), min(points, key=lambda p: p[1])
        return {
            "metric": args.metric,
            "highest": {"month": high[0], "value": high[1]},
            "lowest": {"month": low[0], "value": low[1]},
            "chart": {
                "type": "line",
                "metric": args.metric,
                "x": [f"{p[0]}-01" for p in points],
                "y": [p[1] for p in points],
            },
        }

    def _generate_business_report(self, _: NoArgs) -> dict:
        cards = recommendations.build(self.work, self.lang, self.currency)
        keys = ("category", "priority", "finding", "recommendation", "assumption")
        return {"recommendations": [{k: card[k] for k in keys} for card in cards[:6]]}

    def _bars(self, items: list[dict], metric: str, dimension: str) -> dict:
        return {
            "type": "bar",
            "metric": metric,
            "dimension": dimension,
            "x": [i["name"] for i in items],
            "y": [i["value"] for i in items],
        }
