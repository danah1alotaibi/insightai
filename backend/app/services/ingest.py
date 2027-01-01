"""Turns an uploaded CSV or Excel file into a typed table.

Everything is read as text first. Types are then detected from the values, so no
column names are assumed and nothing is silently converted (leading zeros survive).
"""

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.core.config import get_settings


class IngestError(Exception):
    """`code` is shown to the user through the frontend's translations."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Table:
    frame: pd.DataFrame
    columns: list[dict]
    warnings: list[str] = field(default_factory=list)


NUMERIC_SHARE = 0.95  # share of filled values that must parse for a column to get the type
DATE_SHARE = 0.90
MAX_UNZIPPED = 100 * 1024 * 1024

# Arabic-Indic digits and separators -> ASCII
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
_PLAIN = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_THOUSANDS = r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?"
_NUMBER = re.compile(rf"(?:{_PLAIN}|{_THOUSANDS})")
_ID_NAME = re.compile(r"(^|[\s_\-])(id|no|code)$|^(رقم|رمز|معرف)", re.IGNORECASE)
_DATE_FORMATS = [
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y/%m/%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%m-%d-%Y",
    "%d.%m.%Y",
    "%d/%m/%Y %H:%M",
    "%m/%d/%Y %H:%M",
    "%d %b %Y",
    "%b %d, %Y",
]


def parse_file(filename: str, content: bytes) -> Table:
    if len(content) > get_settings().max_upload_mb * 1024 * 1024:
        raise IngestError("file_too_large")
    if not content.strip():
        raise IngestError("file_empty")
    extension = filename.lower().rsplit(".", 1)[-1]
    if extension == "csv":
        raw = _read_csv(content)
    elif extension == "xlsx":
        raw = _read_excel(content)
    else:
        raise IngestError("file_type")
    return _type_table(raw)


def _read_csv(content: bytes) -> pd.DataFrame:
    if b"\x00" in content[:4096] or content.startswith(b"PK\x03\x04"):
        raise IngestError("file_type")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1256", errors="replace")  # Excel on Arabic Windows
    try:
        separator = csv.Sniffer().sniff(text[:20_000], delimiters=",;\t|").delimiter
    except csv.Error:
        separator = ","
    try:
        return pd.read_csv(
            io.StringIO(text),
            sep=separator,
            dtype=str,
            index_col=False,
            nrows=get_settings().max_rows + 1,
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as exc:
        raise IngestError("file_unreadable") from exc


def _read_excel(content: bytes) -> pd.DataFrame:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            # A small file can expand to gigabytes ("zip bomb"), so check first.
            if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
                raise IngestError("file_too_large")
        return pd.read_excel(
            io.BytesIO(content), dtype=str, engine="openpyxl", nrows=get_settings().max_rows + 1
        )
    except IngestError:
        raise
    except Exception as exc:  # openpyxl raises many different types on damaged files
        raise IngestError("file_unreadable") from exc


def _type_table(raw: pd.DataFrame) -> Table:
    settings = get_settings()
    raw.columns = [str(name).strip()[:100] for name in raw.columns]
    if len(raw.columns) > settings.max_columns:
        raise IngestError("too_many_columns")
    if len(raw) > settings.max_rows:
        raise IngestError("too_many_rows")
    if raw.columns.duplicated().any():
        raise IngestError("duplicate_columns")

    warnings: list[str] = []
    for name in raw.columns:
        text = raw[name].str.strip()
        raw[name] = text.mask(text == "")
    raw = raw.dropna(how="all").reset_index(drop=True)
    empty = [name for name in raw.columns if raw[name].isna().all()]
    if empty and len(raw):
        raw = raw.drop(columns=empty)
        warnings.append("empty_columns_dropped")
    if raw.empty:
        raise IngestError("no_rows")

    typed, columns = {}, []
    for name in raw.columns:
        values, kind, notes = detect_type(name, raw[name])
        typed[name] = values
        invalid = int(values.isna().sum() - raw[name].isna().sum())
        columns.append({"name": name, "type": kind, "invalid": invalid})
        warnings.extend(notes)
    if any(column["invalid"] for column in columns):
        warnings.append("invalid_values")
    return Table(pd.DataFrame(typed), columns, sorted(set(warnings)))


def detect_type(name: str, text: pd.Series) -> tuple[pd.Series, str, list[str]]:
    filled = text.dropna()
    ascii_text = filled.str.translate(_DIGITS)

    is_number = ascii_text.str.fullmatch(_NUMBER.pattern)
    has_leading_zero = ascii_text.str.fullmatch(r"0\d+").any()
    if is_number.mean() >= NUMERIC_SHARE and not has_leading_zero and not _ID_NAME.search(name):
        numbers = pd.to_numeric(ascii_text[is_number].str.replace(",", ""), errors="coerce")
        numbers = numbers.astype("float64").replace([np.inf, -np.inf], np.nan)
        return numbers.reindex(text.index), "numeric", []

    dates, ambiguous = _parse_dates(ascii_text)
    if dates is not None:
        return dates.reindex(text.index), "date", ["ambiguous_dates"] if ambiguous else []

    unique = filled.nunique()
    if _ID_NAME.search(name) or (len(filled) >= 20 and unique / len(filled) > 0.95):
        return text, "identifier", []
    return text, "category" if unique <= 100 else "text", []


def _parse_dates(text: pd.Series) -> tuple[pd.Series | None, bool]:
    """Pick the one format that fits most values. Mixed guessing per cell is unsafe."""
    unique = text.drop_duplicates()
    if not unique.head(200).str.contains(r"\d").mean() > 0.5:
        return None, False
    scores = {}
    for fmt in _DATE_FORMATS:
        parsed = pd.to_datetime(unique, format=fmt, errors="coerce")
        scores[fmt] = parsed.dt.year.between(1900, 2100).sum()
    best = max(scores, key=scores.get)  # first wins a tie, so day-first beats month-first
    result = pd.to_datetime(text, format=best, errors="coerce")
    result = result.where(result.dt.year.between(1900, 2100))
    if result.notna().mean() < DATE_SHARE:
        return None, False
    swapped = best.replace("%d", "%_").replace("%m", "%d").replace("%_", "%m")
    ambiguous = best[:2] in ("%d", "%m") and scores.get(swapped) == scores[best]
    return result, bool(ambiguous)
