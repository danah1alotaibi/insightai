"""Data quality and exploration numbers for one table."""

import math

import pandas as pd


def number(value) -> float | None:
    """JSON has no NaN or infinity, so both become null."""
    if value is None or pd.isna(value) or math.isinf(value):
        return None
    return float(value)


def apply_cleaning(frame: pd.DataFrame, recipe: dict) -> pd.DataFrame:
    if recipe.get("drop_duplicates"):
        frame = frame.drop_duplicates()
    numeric = frame.select_dtypes("number").columns
    if recipe.get("numeric_missing") == "drop":
        frame = frame.dropna(subset=numeric)
    elif recipe.get("numeric_missing") == "median":
        frame = frame.fillna(frame[numeric].median())
    if recipe.get("text_missing") == "label":
        text = [c for c in frame if not pd.api.types.is_numeric_dtype(frame[c])]
        text = [c for c in text if not pd.api.types.is_datetime64_any_dtype(frame[c])]
        frame = frame.fillna(dict.fromkeys(text, "Unknown"))
    return frame.reset_index(drop=True)


def profile(frame: pd.DataFrame, columns: list[dict]) -> dict:
    rows, cells = len(frame), frame.size
    missing = frame.isna().sum()
    duplicates = int(frame.duplicated().sum())
    invalid = sum(column["invalid"] for column in columns)
    completeness = 1 - missing.sum() / cells if cells else 0
    uniqueness = 1 - duplicates / rows if rows else 0
    validity = 1 - invalid / cells if cells else 0

    return {
        "rows": rows,
        "duplicate_rows": duplicates,
        "missing_cells": int(missing.sum()),
        "invalid_cells": invalid,
        "quality": {
            "completeness": number(completeness),
            "uniqueness": number(uniqueness),
            "validity": number(validity),
            "overall": number((completeness + uniqueness + validity) / 3),
        },
        "columns": [
            {
                **column,
                "missing": int(missing[column["name"]]),
                "unique": int(frame[column["name"]].nunique()),
                "stats": _stats(frame[column["name"]], column["type"]),
            }
            for column in columns
        ],
        "correlation": _correlation(frame),
    }


def _stats(values: pd.Series, kind: str) -> dict:
    values = values.dropna()
    if kind == "numeric":
        if values.empty:
            return {}
        q1, median, q3 = values.quantile([0.25, 0.5, 0.75])
        return {
            "min": number(values.min()),
            "q1": number(q1),
            "median": number(median),
            "mean": number(values.mean()),
            "q3": number(q3),
            "max": number(values.max()),
            "std": number(values.std()),
        }
    if kind == "date":
        if values.empty:
            return {}
        return {"first": values.min().date().isoformat(), "last": values.max().date().isoformat()}
    if kind == "identifier":
        return {}
    top = values.value_counts().head(3)
    return {"top": [{"value": str(k), "count": int(v)} for k, v in top.items()]}


def _correlation(frame: pd.DataFrame) -> dict | None:
    """Pearson correlation. Constant columns are left out: theirs is undefined."""
    numeric = frame.select_dtypes("number")
    numeric = numeric[[c for c in numeric if numeric[c].nunique() > 1][:12]]
    if numeric.shape[1] < 2 or len(numeric) < 3:
        return None
    matrix = numeric.corr(min_periods=3)
    return {
        "columns": list(matrix.columns),
        "values": [[number(v) for v in row] for row in matrix.to_numpy()],
    }
