"""KPIs, monthly trend and breakdowns. Only metrics the mapped columns support are returned."""

from datetime import date, timedelta

import pandas as pd

from app.services.mapping import DIMENSIONS, MEASURES
from app.services.profiling import number

TOP_GROUPS = 12


def by_role(frame: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Rename the user's columns to our role names, then derive profit if possible."""
    work = frame[list(mapping.values())].rename(columns={v: k for k, v in mapping.items()})
    if {"revenue", "expenses"} <= set(work.columns):
        derived = work["revenue"] - work["expenses"]
        work["profit"] = work["profit"].fillna(derived) if "profit" in work else derived
    return work


def options(work: pd.DataFrame) -> dict:
    """What the filter controls can offer."""
    dates = work["date"].dropna() if "date" in work else pd.Series(dtype="datetime64[us]")
    return {
        "date_min": dates.min().date().isoformat() if len(dates) else None,
        "date_max": dates.max().date().isoformat() if len(dates) else None,
        "dimensions": {
            role: sorted(work[role].dropna().astype(str).unique())[:200]
            for role in DIMENSIONS
            if role in work
        },
    }


def _between(work: pd.DataFrame, start: date | None, end: date | None) -> pd.DataFrame:
    if start:
        work = work[work["date"] >= pd.Timestamp(start)]
    if end:
        work = work[work["date"] < pd.Timestamp(end) + pd.Timedelta(days=1)]
    return work


def _totals(work: pd.DataFrame) -> dict[str, float | None]:
    totals: dict[str, float | None] = {
        m: number(work[m].sum(min_count=1)) for m in MEASURES if m in work
    }
    if {"revenue", "profit"} <= set(work.columns):
        totals["margin"] = _margin(work)
    totals["rows"] = float(len(work))
    return totals


def _margin(work: pd.DataFrame) -> float | None:
    """Only rows that have both numbers count, otherwise gaps would distort the ratio."""
    both = work[["revenue", "profit"]].dropna()
    revenue = both["revenue"].sum()
    return number(both["profit"].sum() / revenue) if revenue > 0 else None


def _change(value: float | None, previous: float | None) -> float | None:
    if value is None or not previous:
        return None
    return (value - previous) / abs(previous)


def _previous_range(start: date, end: date, compare: str) -> tuple[date, date]:
    if compare == "previous_year":
        year = pd.DateOffset(years=1)
        return (pd.Timestamp(start) - year).date(), (pd.Timestamp(end) - year).date()
    length = (end - start).days + 1
    return start - timedelta(days=length), start - timedelta(days=1)


def analyse(frame: pd.DataFrame, mapping: dict[str, str], *args, **kwargs) -> dict:
    return analyse_roles(by_role(frame, mapping), *args, **kwargs)


def analyse_roles(
    work: pd.DataFrame,
    start: date | None = None,
    end: date | None = None,
    filters: dict[str, list[str]] | None = None,
    compare: str = "previous_period",
) -> dict:
    has_dates = "date" in work and work["date"].notna().any()
    notes: list[str] = []

    data_start = data_end = None
    if has_dates:
        data_start, data_end = work["date"].min().date(), work["date"].max().date()
        if work["date"].isna().any():
            notes.append("rows_without_date")
        work = work[work["date"].notna()]
        start = max(start or data_start, data_start)
        end = min(end or data_end, data_end)
    for role, chosen in (filters or {}).items():
        if role in work and chosen:
            work = work[work[role].isin(chosen)]

    current, previous, comparison = work, None, None
    if has_dates:
        current = _between(work, start, end)
        if compare != "none" and start <= end:
            before = _previous_range(start, end, compare)
            if before[0] >= data_start:  # a half-covered period would show fake growth
                previous = _between(work, *before)
                comparison = {"start": before[0].isoformat(), "end": before[1].isoformat()}
            else:
                notes.append("no_comparison_history")

    if any(current[m].isna().any() for m in MEASURES if m in current):
        notes.append("missing_measures")

    now = _totals(current)
    then = _totals(previous) if previous is not None and len(previous) else {}
    kpis = []
    for key, value in now.items():
        old = then.get(key)
        if key == "margin":  # a ratio changes in percentage points, not percent
            change = value - old if value is not None and old is not None else None
        else:
            change = _change(value, old)
        kpis.append({"key": key, "value": value, "previous": old, "change": change})

    primary = next((m for m in MEASURES if m in work), "rows")
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()} if has_dates else None,
        "comparison": comparison,
        "kpis": kpis,
        "primary": primary,
        "monthly": _monthly(current, start, end) if has_dates and len(current) else [],
        "breakdowns": {
            role: _breakdown(current, previous, role, primary)
            for role in DIMENSIONS
            if role in current
        },
        "notes": notes,
    }


def _monthly(work: pd.DataFrame, start: date, end: date) -> list[dict]:
    months = work["date"].dt.to_period("M")
    result = []
    for month in pd.period_range(start, end, freq="M"):
        rows = work[months == month]
        partial = start > month.start_time.date() or end < month.end_time.date()
        result.append({"month": str(month), "partial": partial, **_totals(rows)})
    return result


def _breakdown(
    current: pd.DataFrame, previous: pd.DataFrame | None, role: str, primary: str
) -> dict:
    def groups(work: pd.DataFrame) -> dict:
        # Missing labels are kept as one group, so the parts add up to the total.
        return {
            None if pd.isna(label) else str(label): _totals(rows)
            for label, rows in work.groupby(role, dropna=False)
        }

    # Long columns (thousands of products) are cut before the per-group work.
    if primary == "rows":
        size = current.groupby(role, dropna=False).size()
    else:
        size = current.groupby(role, dropna=False)[primary].sum()
    size = size.sort_values(ascending=False)
    top = size.index[:TOP_GROUPS]
    keep = current[current[role].isin(top) | (current[role].isna() & top.isna().any())]
    now = groups(keep)
    then = groups(previous[previous[role].isin(top)]) if previous is not None else {}
    items = [
        {
            "label": label,
            **totals,
            "change": _change(totals[primary], then.get(label, {}).get(primary)),
        }
        for label, totals in now.items()
    ]
    items.sort(key=lambda item: item[primary] or 0, reverse=True)
    return {"items": items, "total_groups": int(len(size))}


def rank(
    work: pd.DataFrame,
    role: str,
    metric: str,
    start: date | None = None,
    end: date | None = None,
    filters: dict[str, list[str]] | None = None,
) -> list[dict]:
    """Every named group with its value. Unlike a breakdown it is not cut to the top 12,
    so the weakest group really is the weakest."""
    if start or end:
        work = _between(work, start, end)
    for key, chosen in (filters or {}).items():
        if key in work:
            work = work[work[key].isin(chosen)]
    if work.empty:
        return []
    groups = work.groupby(role)
    margin = pd.Series(dtype=float)
    if {"revenue", "profit"} <= set(work.columns):
        both = work.dropna(subset=["revenue", "profit"]).groupby(role)
        revenue = both["revenue"].sum()
        margin = (both["profit"].sum() / revenue)[revenue > 0]
    values = margin if metric == "margin" else groups[metric].sum(min_count=1)
    return [
        {"label": str(name), "value": float(value), "margin": number(margin.get(name))}
        for name, value in values.dropna().items()
    ]
