"""Anomaly detection at three levels.

1. Transactions: Isolation Forest on values compared with similar sales, confirmed by a
   robust z-score that also explains which number is unusual.
2. Weeks: each region's sales volume and cost level against its own previous eight weeks.
3. Structure: places whose costs are persistently higher for the same products.

Only facts are returned here. Possible explanations live in app/services/narrative.py.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

MIN_ROWS = 100
FOREST_LIMIT = 5.0  # robust z of the forest score
VALUE_LIMIT = 5.0  # robust z of the most unusual value
WEEK_LIMIT = 3.0
BASE_WEEKS = 8
MIN_WEEKLY_ROWS = 8
MAX_TRANSACTIONS = 50
# Values are compared on a log scale. The floor stops tiny, harmless spreads from
# producing huge scores when a group is almost constant.
SPREAD_FLOOR = 0.1


def _robust_z(values: pd.Series, floor: float) -> pd.Series:
    """Like a z-score, but outliers cannot inflate the spread that is meant to reveal them."""
    centre = values.median()
    spread = (values - centre).abs().median() * 1.4826
    return (values - centre) / max(spread, floor)


def _log(values: pd.Series) -> pd.Series:
    return np.log(values.where(values > 0))


def _against_peers(work: pd.DataFrame, values: pd.Series, by: list[str]) -> pd.Series:
    """Difference from the median of similar rows. Small groups use the overall median."""
    if not by:
        return values - values.median()
    keys = [work[key].astype("str").fillna("?") for key in by]
    groups = values.groupby(keys)
    typical = groups.transform("median").where(groups.transform("count") >= 10, values.median())
    return values - typical


def _item_keys(work: pd.DataFrame) -> list[str]:
    return (
        [next(k for k in ("product", "category") if k in work)]
        if ({"product", "category"} & set(work.columns))
        else []
    )


def detect(work: pd.DataFrame) -> dict:
    """`work` uses role names as columns (see analytics.by_role)."""
    measures = [m for m in ("revenue", "expenses", "units") if m in work]
    if len(work) < MIN_ROWS or not measures:
        return {"status": "not_enough_data", "items": [], "checked": [], "total_transactions": 0}
    work = work.reset_index(drop=True)
    cost = None
    if {"revenue", "expenses"} <= set(work.columns):
        ratio = _log(work["expenses"]) - _log(work["revenue"])
        cost = _against_peers(work, ratio, _item_keys(work))

    transactions, flagged = _transactions(work, measures, cost)
    items = transactions[:MAX_TRANSACTIONS]
    checked = ["transactions"]
    if "date" in work and work["date"].notna().any():
        items += _weeks(work[~work.index.isin(flagged)], cost)
        checked.append("weeks")
    if cost is not None:
        items += _structure(work[~work.index.isin(flagged)], cost)
        checked.append("structure")
    order = {"high": 0, "medium": 1, "low": 2}
    kinds = {"volume_drop": 0, "cost_spike": 0, "volume_surge": 1, "excess_cost": 1}
    items.sort(key=lambda i: (order[i["severity"]], kinds.get(i["kind"], 2)))
    return {
        "status": "ok",
        "items": items,
        "checked": checked,
        "total_transactions": len(transactions),
    }


def _transactions(work, measures, cost) -> tuple[list[dict], list[int]]:
    peers = _item_keys(work) + (["segment"] if "segment" in work else [])
    features = pd.DataFrame({m: _against_peers(work, _log(work[m]), peers) for m in measures})
    if cost is not None:
        features["cost"] = cost
    features = features.dropna()
    if len(features) < MIN_ROWS:
        return [], []

    forest = IsolationForest(n_estimators=200, random_state=0, n_jobs=1).fit(features)
    score = _robust_z(pd.Series(-forest.score_samples(features), index=features.index), 1e-6)
    distance = features.apply(_robust_z, floor=SPREAD_FLOOR)
    strongest = distance.abs().max(axis=1)
    hits = score[(score > FOREST_LIMIT) & (strongest > VALUE_LIMIT)]

    result = []
    for row in hits.sort_values(ascending=False).index:
        reason = distance.loc[row].abs().idxmax()
        times = float(np.exp(features.loc[row, reason]))
        extreme = max(times, 1 / times)
        source = work.loc[row]
        result.append(
            {
                "kind": "transaction",
                "severity": "high" if extreme >= 10 else "medium" if extreme >= 4 else "low",
                "place": _text(source.get("branch")) or _text(source.get("region")),
                "start": _day(source.get("date")),
                "end": _day(source.get("date")),
                "row": int(row) + 1,
                "facts": {
                    "reason": reason,
                    "times": round(times, 2),
                    "score": round(float(score[row]), 1),
                    "product": _text(source.get("product")),
                    **{m: _number(source[m]) for m in measures},
                },
            }
        )
    return result, list(hits.index)


def _weeks(work: pd.DataFrame, cost: pd.Series | None) -> list[dict]:
    work = work[work["date"].notna()]
    # Weeks are counted back from the last day, so the newest week is always complete.
    week = -((work["date"].max().normalize() - work["date"].dt.normalize()).dt.days // 7)
    place = work["region"].astype("str") if "region" in work else pd.Series("", index=work.index)
    result = []
    for name, rows in work.groupby(place):
        weeks = week[rows.index]
        full = range(int(week.min()) + 1, 1)  # the oldest week may be cut off
        count = rows.groupby(weeks).size().reindex(full, fill_value=0).astype(float)
        if len(count) < BASE_WEEKS + 6 or count.median() < MIN_WEEKLY_ROWS:
            continue
        base = count.shift(1).rolling(BASE_WEEKS).median()
        # Square roots make the spread of counts roughly equal for small and large branches.
        z = _robust_z((np.sqrt(count) - np.sqrt(base)).dropna(), 0.5)
        change = count / base - 1
        for sign, kind in ((-1, "volume_drop"), (1, "volume_surge")):
            hit = [w for w in z.index if sign * z[w] > WEEK_LIMIT and abs(change[w]) >= 0.4]
            result += _periods(work, rows, weeks, hit, kind, name, count, base)
        if cost is not None:
            level = cost[rows.index].groupby(weeks).median().reindex(full)
            usual = level.shift(1).rolling(BASE_WEEKS, min_periods=4).median()
            jump = (level - usual).dropna()
            z = _robust_z(jump, 0.03)
            hit = [w for w in z.index if z[w] > WEEK_LIMIT and jump[w] > 0.15 and count[w] >= 4]
            result += _periods(
                work, rows, weeks, hit, "cost_spike", name, np.exp(level), np.exp(usual)
            )
    return result


def _periods(work, rows, weeks, hit, kind, name, observed, usual) -> list[dict]:
    """Joins neighbouring weeks into one finding."""
    runs: list[list[int]] = []
    for w in sorted(hit):
        if runs and w - runs[-1][-1] == 1:
            runs[-1].append(w)
        else:
            runs.append([w])
    last = work["date"].max().normalize()
    result = []
    for run in runs:
        now, before = float(observed[run].mean()), float(usual[run[0]])
        change = now / before - 1
        inside = rows[weeks.isin(run)]
        facts = {"observed": round(now, 2), "usual": round(before, 2), "change": round(change, 3)}
        for measure in ("revenue", "expenses"):
            if measure in inside:
                facts[measure] = _number(inside[measure].sum())
        result.append(
            {
                "kind": kind,
                "severity": "high" if abs(change) >= 0.6 else "medium",
                "place": str(name) or None,
                "start": _day(last + pd.Timedelta(days=run[0] * 7 - 6)),
                "end": _day(last + pd.Timedelta(days=run[-1] * 7)),
                "facts": facts,
            }
        )
    return result


def _structure(work: pd.DataFrame, cost: pd.Series) -> list[dict]:
    """Same products, higher cost: compares each place with all the others."""
    role = next((r for r in ("region", "branch", "department") if r in work), None)
    if role is None or work[role].nunique() < 2:
        return []
    cost = cost[work.index].dropna().clip(-0.5, 0.5)  # one bad week must not decide this
    label = work.loc[cost.index, role]
    result = []
    for name in label.dropna().unique():
        here, others = cost[label == name], cost[label != name]
        if len(here) < 50 or len(others) < 50:
            continue
        gap = here.median() - others.median()
        error = 1.253 * np.sqrt(here.var() / len(here) + others.var() / len(others))
        if gap > 0.015 and gap / error > 4:
            spent = float(work.loc[here.index, "expenses"].sum())
            result.append(
                {
                    "kind": "excess_cost",
                    "severity": "medium" if gap >= 0.05 else "low",
                    "place": str(name),
                    "start": None,
                    "end": None,
                    "facts": {
                        "change": round(float(np.exp(gap) - 1), 4),
                        "expenses": _number(spent),
                        "extra": _number(spent * (1 - np.exp(-gap))),
                    },
                }
            )
    return result


def _text(value) -> str | None:
    return None if value is None or pd.isna(value) else str(value)


def _day(value) -> str | None:
    return None if value is None or pd.isna(value) else pd.Timestamp(value).date().isoformat()


def _number(value) -> float | None:
    return None if pd.isna(value) else round(float(value), 2)
