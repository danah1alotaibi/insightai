"""PDF report, CSV export and the short digest used by automations."""

import csv
import io
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from app.models import Dataset
from app.services import analytics, insights, recommendations, svg
from app.services.narrative import (
    Lang,
    amount,
    describe_anomaly,
    group,
    label,
    money,
    percent,
    span,
)

_templates = Environment(
    loader=FileSystemLoader(Path(__file__).parent.parent / "templates"), autoescape=True
)
REPORT_HORIZON = 30

TEXT = {
    "en": {
        "title": "Business performance report",
        "synthetic": "Synthetic data",
        "created": "Created",
        "summary": "Executive summary",
        "kpis": "Key figures",
        "metric": "Metric",
        "value": "Value",
        "before": "Earlier period",
        "change": "Change",
        "charts": "Performance",
        "monthly": "Monthly performance",
        "anomalies": "Anomalies",
        "fact": "Observed",
        "hypothesis": "Possible explanations, not verified",
        "steps": "Next steps",
        "forecast": "Forecast",
        "model": "Model",
        "validation": "Validation MAE",
        "test_mae": "Test MAE",
        "test_rmse": "Test RMSE",
        "recommendations": "Recommendations",
        "priority": "Priority",
        "finding": "Finding",
        "recommendation": "Recommendation",
        "assumption": "Assumption",
        "none": "The data does not support a recommendation yet.",
        "method": "Method and limitations",
        "risk": "Risk",
        "growth": "Growth",
        "cost": "Cost",
        "performance": "Performance",
        "actual": "Actual",
        "expected": "Forecast",
        "method_lines": [
            "All figures are calculated from the uploaded data. Missing amounts are left out, so"
            " totals may be lower than the real figures.",
            "Margin uses only records that have both revenue and profit.",
            "Unusual transactions are found with an Isolation Forest and confirmed with a robust"
            " z-score. Some flagged records will be normal, and some problems may be missed.",
            "Forecast models are chosen on earlier periods and scored once on the newest days,"
            " which they had not seen. MAE is the average daily error.",
            "Explanations are ideas to check. The data shows where something changed, not why.",
            "Recommendations come from fixed rules, not from a financial adviser.",
        ],
    },
    "ar": {
        "title": "تقرير أداء الأعمال",
        "synthetic": "بيانات اصطناعية",
        "created": "تاريخ الإنشاء",
        "summary": "الملخص التنفيذي",
        "kpis": "المؤشرات الرئيسية",
        "metric": "المؤشر",
        "value": "القيمة",
        "before": "الفترة السابقة",
        "change": "التغير",
        "charts": "الأداء",
        "monthly": "الأداء الشهري",
        "anomalies": "الحالات الشاذة",
        "fact": "الملاحظ",
        "hypothesis": "تفسيرات محتملة غير مؤكدة",
        "steps": "الخطوات التالية",
        "forecast": "التنبؤ",
        "model": "النموذج",
        "validation": "MAE للتحقق",
        "test_mae": "MAE للاختبار",
        "test_rmse": "RMSE للاختبار",
        "recommendations": "التوصيات",
        "priority": "الأولوية",
        "finding": "النتيجة",
        "recommendation": "التوصية",
        "assumption": "الافتراض",
        "none": "لا توجد توصيات تدعمها البيانات حاليًا.",
        "method": "المنهجية والقيود",
        "risk": "خطر",
        "growth": "نمو",
        "cost": "تكلفة",
        "performance": "أداء",
        "actual": "الفعلي",
        "expected": "المتوقع",
        "method_lines": [
            "جميع الأرقام محسوبة من البيانات المرفوعة. المبالغ المفقودة مستبعدة، فقد تكون"
            " الإجماليات أقل من الواقع.",
            "يُحسب الهامش من السجلات التي تحتوي على الإيراد والربح معًا.",
            "تُكتشف العمليات غير المعتادة بنموذج Isolation Forest وتُؤكَّد بمقياس z المتين. بعض"
            " السجلات المحددة قد تكون طبيعية، وقد تفوت بعض المشكلات.",
            "تُختار نماذج التنبؤ على فترات سابقة ثم تُقيَّم مرة واحدة على أحدث الأيام التي لم"
            " ترها. MAE هو متوسط الخطأ اليومي.",
            "التفسيرات أفكار تحتاج إلى تحقق. البيانات تبين أين حدث التغير، لا سببه.",
            "التوصيات ناتجة عن قواعد ثابتة، وليست استشارة مالية.",
        ],
    },
}


def _no_fetch(url: str, *_args, **_kwargs):
    """The report needs no files or web pages, so the renderer may not load any."""
    raise ValueError("External content is not allowed in reports")


def _overview(work: pd.DataFrame, dataset: Dataset, lang: Lang) -> dict:
    year = recommendations.last_year(work)
    found = insights.find_anomalies(work)
    return {
        "year": year,
        "kpis": {k["key"]: k for k in year["kpis"]},
        "anomalies": found["items"],
        "anomaly_check": found["status"] == "ok",
        "forecast": insights.forecast_metric(work, year["primary"], REPORT_HORIZON),
        "cards": recommendations.build(work, lang, dataset.currency),
    }


def _change(kpi: dict, lang: Lang) -> str:
    if kpi["change"] is None:
        return "–"
    text = percent(kpi["change"], True)
    return text[:-1] + (" نقطة" if lang == "ar" else " points") if kpi["key"] == "margin" else text


def _summary(data: dict, lang: Lang, currency: str | None) -> list[str]:
    ar = lang == "ar"
    metric = data["year"]["primary"]
    main = data["kpis"][metric]
    line = f"{label(metric, lang)}: {amount(metric, main['value'], currency)}"
    if main["change"] is not None:
        line += f" ({_change(main, lang)})"
    lines = [line]
    if data["kpis"].get("margin", {}).get("value") is not None:
        lines.append(f"{label('margin', lang)}: {percent(data['kpis']['margin']['value'])}")
    high = sum(i["severity"] == "high" for i in data["anomalies"])
    checked = (
        f"الحالات الشاذة: {len(data['anomalies'])}، منها {high} عالية الخطورة"
        if ar
        else f"Anomalies: {len(data['anomalies'])}, of which {high} are high severity"
    )
    too_few = (
        "السجلات قليلة على كشف الحالات الشاذة" if ar else "Too few records to look for anomalies"
    )
    lines.append(checked if data["anomaly_check"] else too_few)
    if data["forecast"]["status"] == "ok":
        total = data["forecast"]["total"]
        value, low, high_end = (
            amount(metric, total[k], currency) for k in ("value", "low", "high")
        )
        lines.append(
            f"المتوقع خلال {REPORT_HORIZON} يومًا: نحو {value} (من {low} إلى {high_end})"
            if ar
            else f"Expected over the next {REPORT_HORIZON} days: about {value}"
            f" (between {low} and {high_end})"
        )
    if data["cards"]:
        lines.append(data["cards"][0]["finding"])
    return lines


def build_pdf(work: pd.DataFrame, dataset: Dataset, lang: Lang, sections: set[str]) -> bytes:
    from weasyprint import HTML  # loads system libraries, so only when a PDF is made

    t, currency = TEXT[lang], dataset.currency
    data = _overview(work, dataset, lang)
    year = data["year"]
    period, comparison = year["period"], year["comparison"]
    context = {
        "t": t,
        "lang": lang,
        "ar": lang == "ar",
        "name": dataset.name,
        "synthetic": dataset.is_synthetic,
        "created": datetime.now(UTC).strftime("%Y/%m/%d" if lang == "ar" else "%d %b %Y"),
        "period": span(period["start"], period["end"], lang) if period else "",
        "summary": _summary(data, lang, currency),
        "kpis": [],
        "comparison": f"{t['before']}: {span(comparison['start'], comparison['end'], lang)}"
        if comparison
        else "",
        "charts": [],
        "anomalies": None,
        "forecast": None,
        "cards": None,
    }
    if "kpis" in sections:
        context["kpis"] = [
            (
                label(k["key"], lang),
                amount(k["key"], k["value"], currency),
                amount(k["key"], k["previous"], currency),
                _change(k, lang),
            )
            for k in year["kpis"]
        ]
    if "charts" in sections:
        context["charts"] = _charts(year, lang)
    if "anomalies" in sections:
        items = [
            i
            for kind in (False, True)  # weeks and structure first, then transactions
            for i in data["anomalies"]
            if (i["kind"] == "transaction") == kind
        ][:8]
        context["anomalies"] = [
            {**describe_anomaly(i, lang, currency), "severity_label": label(i["severity"], lang)}
            for i in items
        ]
        total = len(data["anomalies"])
        context["anomaly_count"] = (
            f"العدد: {total}. يعرض التقرير أبرز {len(items)}."
            if lang == "ar"
            else f"{total} found. The {len(items)} most important are shown."
        )
    if "forecast" in sections:
        context["forecast"] = _forecast(data["forecast"], year["primary"], lang, currency)
    if "recommendations" in sections:
        context["cards"] = [
            {
                **c,
                "category_label": t[c["category"]],
                "priority_label": label(c["priority"], lang),
            }
            for c in data["cards"]
        ]
    html = _templates.get_template("report.html").render(context)
    return HTML(string=html, url_fetcher=_no_fetch).write_pdf()


def _charts(year: dict, lang: Lang) -> list[dict]:
    charts = []
    metric = year["primary"]
    if len(year["monthly"]) > 1:
        colors = {"revenue": svg.TEAL, "expenses": svg.ORANGE, "profit": svg.INDIGO}
        shown = [m for m in colors if any(row.get(m) is not None for row in year["monthly"])]
        series = [
            (label(m, lang), colors.get(m, svg.TEAL), [row.get(m) for row in year["monthly"]])
            for m in shown or [metric]
        ]
        drawing = svg.line_chart([r["month"] for r in year["monthly"]], [s[1:] for s in series])
        charts.append(
            {
                "title": TEXT[lang]["monthly"],
                "legend": [s[:2] for s in series],
                "svg": Markup(drawing),
            }
        )
    for role in ("region", "product", "branch", "category"):
        items = year["breakdowns"].get(role, {}).get("items", [])
        if items and len(charts) < 3:
            top = max((i[metric] or 0 for i in items), default=0) or 1
            bars = [
                {
                    "name": group(i["label"], lang),
                    "width": round(max(i[metric] or 0, 0) / top * 100, 1),
                    "value": svg.short(i[metric] or 0),
                }
                for i in items[:8]
            ]
            title = f"{label(metric, lang)} – {label(role, lang)}"
            charts.append({"title": title, "bars": bars})
    return charts


def _forecast(result: dict, metric: str, lang: Lang, currency: str | None) -> dict:
    from app.agent.compose import error_text

    if result["status"] != "ok":
        return {"lines": [error_text({"error": result["status"], **result}, lang)], "svg": None}
    ar = lang == "ar"
    history, future = result["history"][-60:], result["forecast"]
    gap = [None] * len(history)
    labels = [p["date"][5:] for p in history + future]
    drawing = svg.line_chart(
        labels,
        [
            (svg.TEAL, [p["value"] for p in history] + [None] * len(future)),
            (svg.ORANGE, gap + [p["value"] for p in future]),
        ],
        (gap + [p["low"] for p in future], gap + [p["high"] for p in future]),
    )
    legend = [(TEXT[lang]["actual"], svg.TEAL), (TEXT[lang]["expected"], svg.ORANGE)]
    total = {k: amount(metric, v, currency) for k, v in result["total"].items()}
    coverage = percent(result["test"]["coverage"])
    lines = [
        f"{label(metric, lang)}: نحو {total['value']} خلال {result['horizon']} يومًا، والمدى"
        f" المرجح من {total['low']} إلى {total['high']}."
        if ar
        else f"{label(metric, lang)}: about {total['value']} over {result['horizon']} days,"
        f" likely between {total['low']} and {total['high']}.",
        f"النموذج المختار: {label(result['model'], lang)}. استُهدف أن يشمل المدى 80% من الأيام،"
        f" وشمل فعليًا {coverage} منها في الاختبار."
        if ar
        else f"Chosen model: {label(result['model'], lang)}. The daily range aims to contain 80%"
        f" of days and contained {coverage} in the test.",
    ]
    if not result["beats_baseline"]:
        lines.append(
            "لم يتفوق النموذج على الطريقة البسيطة في الاختبار، فتعامل مع النتيجة بحذر."
            if ar
            else "The model did not beat the simple method in the test, so treat this with care."
        )
    scores = [
        (
            label(name, lang),
            *(money(s[k], None) for k in ("validation_mae", "test_mae", "test_rmse")),
        )
        for name, s in result["scores"].items()
    ]
    return {"lines": lines, "svg": Markup(drawing), "scores": scores, "legend": legend}


def _safe_cell(value) -> str:
    """Spreadsheets run cells that start with these characters as formulas."""
    if value is None:
        return ""
    if isinstance(value, int | float):
        return str(value)
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def build_csv(work: pd.DataFrame, dataset: Dataset, lang: Lang) -> bytes:
    """One row per result, so it can be filtered and pivoted."""
    full = analytics.analyse_roles(work, compare="none")
    rows: list[tuple] = []
    for k in full["kpis"]:
        rows.append(("kpi", "", "", k["key"], k["value"], ""))
    for month in full["monthly"]:
        for key, value in month.items():
            if key not in ("month", "partial"):
                rows.append(("monthly", month["month"], "", key, value, ""))
    for role, block in full["breakdowns"].items():
        for item in block["items"]:
            for key, value in item.items():
                if key not in ("label", "change"):
                    rows.append((role, "", group(item["label"], lang), key, value, ""))
    for raw in insights.find_anomalies(work)["items"]:
        item = describe_anomaly(raw, lang, dataset.currency)
        rows.append(
            ("anomaly", item["start"], item["place"], item["kind"], item["severity"],
             " | ".join(item["facts"]))
        )  # fmt: skip
    forecast = insights.forecast_metric(work, full["primary"], REPORT_HORIZON)
    for point in forecast.get("forecast", []):
        for key in ("value", "low", "high"):
            rows.append(("forecast", point["date"], "", f"{full['primary']}_{key}", point[key], ""))
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["section", "date", "name", "metric", "value", "details"])
    writer.writerows([_safe_cell(cell) for cell in row] for row in rows)
    return out.getvalue().encode("utf-8-sig")  # the mark makes Excel read Arabic correctly


def digest(work: pd.DataFrame, dataset: Dataset, lang: Lang) -> dict:
    data = _overview(work, dataset, lang)
    newest = None
    if "date" in work and work["date"].notna().any():
        newest = work["date"].max().normalize()
    recent = [
        i
        for i in data["anomalies"]
        if newest is not None
        and i["end"]
        and pd.Timestamp(i["end"]) > newest - pd.Timedelta(days=30)
        and i["severity"] == "high"
    ]
    lines = _summary(data, lang, dataset.currency)
    for item in recent[:5]:
        described = describe_anomaly(item, lang, dataset.currency)
        lines.append(f"{described['title']} ({described['when']}): {described['facts'][0]}")
    return {
        "dataset": dataset.name,
        "is_synthetic": dataset.is_synthetic,
        "data_until": newest.date().isoformat() if newest is not None else None,
        "recent_high_anomalies": len(recent),
        "alert": bool(recent),
        "message": "\n".join(lines),
    }
