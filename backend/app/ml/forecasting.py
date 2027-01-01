"""Daily forecasting with time-based validation.

The newest `horizon` days are locked away as a final test. Models are compared on three
earlier windows, the winner is fixed, and only then is it scored on the final test. Every
model must also beat a simple baseline, otherwise the baseline is used.

No leakage: features are calendar facts known in advance. No feature uses later sales.
"""

import numpy as np
import pandas as pd
from hijridate import Gregorian
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZONS = (30, 60, 90)
FOLDS = 3
MIN_TRAIN_DAYS = 120
COVERAGE = 0.8  # the prediction interval should contain the real value 80% of the time
SIMULATIONS = 2000


def required_days(horizon: int) -> int:
    return MIN_TRAIN_DAYS + (FOLDS + 1) * horizon


def daily_series(work: pd.DataFrame, metric: str) -> pd.Series:
    """One value per day. Days without records count as zero sales."""
    rows = work[work["date"].notna()]
    daily = rows.groupby(rows["date"].dt.normalize())[metric].sum()
    return daily.asfreq("D", fill_value=0.0).astype(float)


def _calendar(days: pd.DatetimeIndex, origin: pd.Timestamp) -> pd.DataFrame:
    """Facts about each date. Hijri seasons move about 11 days a year, so a plain
    month-of-year feature would put Ramadan in the wrong place."""
    hijri = [Gregorian(d.year, d.month, d.day).to_hijri() for d in days]
    features = {
        "trend": (days - origin).days / 365.25,
        "ramadan": [float(h.month == 9) for h in hijri],
        "eid": [
            float((h.month == 10 and h.day <= 4) or (h.month == 12 and 9 <= h.day <= 13))
            for h in hijri
        ],
        "hajj": [float(h.month == 12 and h.day <= 8) for h in hijri],
    }
    for weekday in range(7):
        features[f"weekday_{weekday}"] = (days.day_of_week == weekday).astype(float)
    angle = 2 * np.pi * days.day_of_year / 365.25
    for k in (1, 2):
        features[f"sin_{k}"], features[f"cos_{k}"] = np.sin(k * angle), np.cos(k * angle)
    return pd.DataFrame(features, index=days)


def _baseline(train: pd.Series, days: pd.DatetimeIndex) -> np.ndarray:
    """Average of the same weekday over the last eight weeks."""
    recent = train.iloc[-56:]
    means = recent.groupby(recent.index.day_of_week).mean()
    return means.reindex(days.day_of_week).to_numpy()


def _fit(model, yearly: bool):
    def predict(train: pd.Series, days: pd.DatetimeIndex) -> np.ndarray:
        # Extreme days are capped for training only. Scores always use the real values.
        limit = train.median() + 5 * (train - train.median()).abs().median() * 1.4826
        target = train.clip(upper=limit) if limit > 0 else train
        x, future = _calendar(train.index, train.index[0]), _calendar(days, train.index[0])
        if not yearly or len(train) < 365:  # a yearly shape needs a full year to learn from
            drop = [c for c in x if c.startswith(("sin", "cos"))]
            x, future = x.drop(columns=drop), future.drop(columns=drop)
        # Capping lowers the average, so the mean is restored afterwards.
        lift = train.mean() / target.mean() if target.mean() > 0 else 1.0
        return model().fit(x, target).predict(future) * lift

    return predict


MODELS = {
    "baseline": _baseline,
    "ridge": _fit(lambda: make_pipeline(StandardScaler(), Ridge(alpha=10.0)), yearly=False),
    "ridge_yearly": _fit(lambda: make_pipeline(StandardScaler(), Ridge(alpha=10.0)), yearly=True),
    "boosting": _fit(
        lambda: HistGradientBoostingRegressor(
            max_iter=80, learning_rate=0.05, max_depth=3, min_samples_leaf=20, random_state=0
        ),
        yearly=False,
    ),
}


def _predict(name: str, train: pd.Series, days: pd.DatetimeIndex, floor: float | None):
    values = MODELS[name](train, days)
    return values if floor is None else np.maximum(values, floor)


def _mae(actual, predicted) -> float:
    return float(np.mean(np.abs(actual - predicted)))


def _rmse(actual, predicted) -> float:
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def forecast(series: pd.Series, horizon: int) -> dict:
    needed = required_days(horizon)
    if len(series) < needed:
        return {"status": "not_enough_data", "days": len(series), "needed": needed}
    if (series.iloc[-needed:] != 0).mean() < 0.5:
        return {"status": "too_sparse", "days": len(series), "needed": needed}
    floor = 0.0 if series.min() >= 0 else None  # profit may be negative, sales may not

    history, test = series.iloc[:-horizon], series.iloc[-horizon:]
    errors: dict[str, list[np.ndarray]] = {name: [] for name in MODELS}
    for fold in range(FOLDS, 0, -1):
        cut = len(history) - fold * horizon
        train, valid = history.iloc[:cut], history.iloc[cut : cut + horizon]
        for name in MODELS:
            errors[name].append(valid.to_numpy() - _predict(name, train, valid.index, floor))
    validation = {n: float(np.mean([np.abs(e).mean() for e in errors[n]])) for n in MODELS}
    chosen = min(validation, key=validation.get)

    # The only time the final test is used: to score the choice that is already made.
    scores = {}
    for name in MODELS:
        predicted = _predict(name, history, test.index, floor)
        scores[name] = {
            "validation_mae": round(validation[name], 2),
            "test_mae": round(_mae(test, predicted), 2),
            "test_rmse": round(_rmse(test, predicted), 2),
            "test_total": round(float(predicted.sum()), 2),
        }
        if name == chosen:
            tested = predicted
    residuals = np.concatenate(errors[chosen])
    low, high = np.quantile(residuals, [(1 - COVERAGE) / 2, (1 + COVERAGE) / 2])
    inside = (test >= tested + low) & (test <= tested + high)

    # Future: retrain on everything, and learn the spread from the newest errors too.
    residuals = np.concatenate([residuals, test.to_numpy() - tested])
    low, high = np.quantile(residuals, [(1 - COVERAGE) / 2, (1 + COVERAGE) / 2])
    days = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=horizon)
    values = _predict(chosen, series, days, floor)
    lower = values + low if floor is None else np.maximum(values + low, floor)
    total_low, total_high = _total_range(residuals, horizon)
    total = float(values.sum())
    same_length = float(series.iloc[-horizon:].sum())
    return {
        "status": "ok",
        "horizon": horizon,
        "model": chosen,
        "scores": scores,
        "beats_baseline": scores[chosen]["test_mae"] < scores["baseline"]["test_mae"],
        "test": {
            "start": test.index[0].date().isoformat(),
            "end": test.index[-1].date().isoformat(),
            "actual_total": round(float(test.sum()), 2),
            "coverage": round(float(inside.mean()), 3),
            "predicted": _points(test.index, tested),
        },
        "history": _points(series.index[-max(180, 2 * horizon) :], series),
        "forecast": [
            {"date": d.date().isoformat(), "value": round(v, 2), "low": round(a, 2), "high": b}
            for d, v, a, b in zip(
                days, values, lower, (values + high).round(2).tolist(), strict=True
            )
        ],
        "total": {
            "value": round(total, 2),
            "low": round(total + total_low if floor is None else max(total + total_low, 0), 2),
            "high": round(total + total_high, 2),
            "previous": round(same_length, 2),
        },
        "target_coverage": COVERAGE,
    }


def _total_range(residuals: np.ndarray, horizon: int) -> tuple[float, float]:
    """Range for the sum. Whole weeks of past errors are drawn, because good and bad days
    come in runs and drawing single days would make the range too narrow."""
    rng = np.random.default_rng(0)
    blocks = int(np.ceil(horizon / 7))
    starts = rng.integers(0, len(residuals) - 6, size=(SIMULATIONS, blocks))
    draws = residuals[starts[..., None] + np.arange(7)].reshape(SIMULATIONS, -1)[:, :horizon]
    low, high = np.quantile(draws.sum(axis=1), [(1 - COVERAGE) / 2, (1 + COVERAGE) / 2])
    return float(low), float(high)


def _points(days: pd.DatetimeIndex, values) -> list[dict]:
    if isinstance(values, pd.Series):
        values = values.reindex(days)
    return [
        {"date": d.date().isoformat(), "value": round(float(v), 2)}
        for d, v in zip(days, values, strict=True)
    ]
