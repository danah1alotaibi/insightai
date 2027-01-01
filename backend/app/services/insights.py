"""One entry point for anomalies and forecasts, shared by the API, the agent and reports."""

import pandas as pd

from app.ml import anomalies as detector
from app.ml import forecasting


def find_anomalies(work: pd.DataFrame) -> dict:
    return detector.detect(work)


def forecast_metric(work: pd.DataFrame, metric: str, horizon: int) -> dict:
    if "date" not in work or metric not in work or work["date"].notna().sum() == 0:
        return {"status": "not_supported"}
    result = forecasting.forecast(forecasting.daily_series(work, metric), horizon)
    return {"metric": metric, **result}
