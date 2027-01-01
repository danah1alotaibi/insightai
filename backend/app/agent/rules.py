"""Demo mode: understands common questions with fixed rules. No language model involved."""

import re

import pandas as pd

from app.services.mapping import DIMENSIONS

_ARABIC = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": None}
    | {chr(c): None for c in range(0x64B, 0x653)}
    | {chr(0x660 + d): str(d) for d in range(10)}
)

_INTENTS = [  # the first match wins
    (
        "forecast",
        r"forecast|predict|expect|next (month|quarter|\d+)|متوقع|توقع|تنبؤ|قادم|مقبل|الجاي",
    ),
    ("report", r"\breport\b|تقرير"),
    ("risk", r"\brisks?\b|threat|مخاطر|خطر|خطوره"),
    ("anomaly", r"anomal|unusual|abnormal|outlier|strange|شاذ|غير طبيعي|غير معتاد|غريب"),
    (
        "improve",
        r"improve|recommend|suggest|optimi|reduce|تحسين|احسن|نحسن|توصي|اقتراح|تقليل|خفض ال",
    ),
    (
        "compare",
        r"\bwhy\b|decreas|declin|drop|fell|\bdown\b|increas|\bgrow|compare|chang|لماذا|ليش|ليه"
        r"|انخفض|نزل|تراجع|ارتفع|زاد|قارن|مقارن|نمو|تغير",
    ),
    ("chart", r"chart|graph|plot|trend|رسم|مخطط|اتجاه"),
    (
        "summary",
        r"summar|overview|describe|what data|which data|columns|ملخص|نظره|وصف|ماهي البيانات",
    ),
]
_LOW = r"worst|weak|lowest|least|poor|bottom|اضعف|اقل|اسوا|ادني"
_HIGH = r"best|top|most|highest|strong|افضل|اكثر|اعلي|اقوي|اكبر"
_METRICS = [
    ("margin", r"margin|هامش"),
    ("profit", r"profit|ربح|ارباح"),
    ("expenses", r"expens|\bcosts?\b|spend|مصروف|تكلف|تكاليف|نفقات"),
    ("units", r"\bunits?\b|quantit|وحدات|كميه|كميات"),
    ("revenue", r"revenue|sales|income|ايراد|مبيعات|دخل"),
]
_DIMENSIONS = {
    "product": r"products?|items?|منتج",
    "category": r"categor|فئه|فئات|تصنيف",
    "region": r"regions?|\bcit(y|ies)\b|\bareas?\b|منطق|مناطق|مدينه|مدن",
    "branch": r"branch|stores?|فرع|فروع",
    "department": r"departments?|قسم|اقسام",
    "segment": r"segments?|customers?|شريحه|شرائح|عملاء|زبائن",
}
_PERIODS = [
    ("last_12_months", r"year|12 months|سنه|عام|سنوي"),
    ("last_6_months", r"(6|six) months|half|سته اشهر|6 اشهر"),
    ("last_3_months", r"quarter|(3|three) months|ربع|ثلاثه اشهر|3 اشهر"),
    ("last_month", r"month|شهر"),
]
_CITIES = {
    "الرياض": "Riyadh",
    "جده": "Jeddah",
    "مكه": "Makkah",
    "الدمام": "Dammam",
    "المدينه المنوره": "Madinah",
}


def is_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0621-\u064A]", text))


def _simple(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().translate(_ARABIC))


def _first(pairs, text: str, default=None):
    return next((name for name, pattern in pairs if re.search(pattern, text)), default)


def _filters(text: str, work: pd.DataFrame) -> dict[str, str]:
    for arabic, english in _CITIES.items():
        text = text.replace(arabic, f"{arabic} {english.lower()}")
    found = {}
    for role in DIMENSIONS:
        if role not in work or work[role].nunique() > 500:
            continue
        for name in sorted(work[role].dropna().astype(str).unique(), key=len, reverse=True):
            if len(name) >= 3 and re.search(rf"(?<!\w){re.escape(_simple(name))}(?!\w)", text):
                found[role] = name
                break
    return found


def plan(question: str, work: pd.DataFrame) -> list[dict]:
    """Returns tool calls, or nothing when the question is not understood."""
    text = _simple(question)
    filters = _filters(text, work)
    plain = text
    for city in ("المدينه المنوره",):  # "Madinah" contains the Arabic word for "city"
        plain = plain.replace(city, "")
    intent = _first(_INTENTS, plain)
    dimension = _first(_DIMENSIONS.items(), plain)
    metric = _first(_METRICS, plain)
    period = _first(_PERIODS, plain)
    base = metric if metric not in (None, "margin") else "profit" if metric else "revenue"
    ranking = re.search(f"{_LOW}|{_HIGH}", plain)

    def call(name, **args):
        return {"name": name, "args": args}

    if intent == "forecast":
        days = re.search(r"(30|60|90)", plain)
        horizon = int(days[1]) if days else 30 if period == "last_month" else 90
        return [call("forecast_metrics", metric=base, horizon=horizon)]
    if intent in ("report", "risk", "improve"):
        calls = [call("generate_business_report")]
        return calls + ([call("detect_anomalies")] if intent == "risk" else [])
    if intent == "anomaly":
        return [call("detect_anomalies", period=period or "all")]
    if ranking and dimension and intent != "compare":
        order = "lowest" if re.search(_LOW, plain) else "highest"
        return [
            call(
                "rank_groups",
                dimension=dimension,
                metric=metric or "revenue",
                order=order,
                period=period or "last_12_months",
                filters={k: v for k, v in filters.items() if k != dimension},
            )
        ]
    if intent == "compare":
        yearly = re.search(r"last year|العام الماضي|السنه الماضيه", plain)
        if yearly and not re.search(r"month|شهر", plain):
            period = "last_12_months"
        return [
            call(
                "compare_periods",
                metric=base,
                period=period or "last_month",
                compare="previous_year" if yearly else "previous_period",
                filters=filters,
            ),
            call("detect_anomalies", period=period or "last_month"),
        ]
    if intent == "chart":
        args = {"metric": base, "filters": filters, "period": period or "last_12_months"}
        return [call("generate_chart", dimension=dimension, **args)]
    if intent == "summary":
        return [call("get_dataset_summary")]
    if dimension and not filters:
        args = {"dimension": dimension, "metric": metric or "revenue"}
        return [call("rank_groups", period=period or "last_12_months", **args)]
    if metric or filters:
        return [call("calculate_kpis", period=period or "last_12_months", filters=filters)]
    return []
