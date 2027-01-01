"""Links business roles (revenue, region...) to whatever the user's columns are called."""

import re

MEASURES = ("revenue", "expenses", "profit", "units")
DIMENSIONS = ("product", "category", "region", "branch", "department", "segment")

# Order matters: "Product Category" must match category before product gets a chance.
_KEYWORDS: dict[str, list[str]] = {
    "date": ["date", "day", "month", "time", "التاريخ", "تاريخ"],
    "profit": ["net profit", "profit", "الربح", "ربح"],
    "expenses": ["expenses", "expense", "cost", "costs", "المصروفات", "مصروفات", "التكلفة"],
    "revenue": ["revenue", "sales", "amount", "turnover", "الإيرادات", "إيرادات", "المبيعات"],
    "units": ["units sold", "units", "quantity", "qty", "الكمية", "كمية"],
    "category": ["category", "الفئة", "فئة", "التصنيف"],
    "segment": ["segment", "customer type", "شريحة", "نوع العميل"],
    "department": ["department", "dept", "القسم", "قسم", "الإدارة"],
    "branch": ["branch", "store", "shop", "الفرع", "فرع"],
    "region": ["region", "city", "area", "state", "المنطقة", "منطقة", "المدينة"],
    "product": ["product", "item", "sku", "المنتج", "منتج", "الصنف"],
}
_NOT_A_TOTAL = {"margin", "percent", "pct", "rate", "price", "unit", "per", "هامش", "سعر", "نسبة"}


def allowed_types(role: str) -> set[str]:
    if role == "date":
        return {"date"}
    if role in MEASURES:
        return {"numeric"}
    return {"category", "text", "identifier"}


def suggest_mapping(columns: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for role, keywords in _KEYWORDS.items():
        best: tuple[int, str] | None = None
        for column in columns:
            name = column["name"]
            if name in mapping.values() or column["type"] not in allowed_types(role):
                continue
            words = re.sub(r"[\W_]+", " ", name.lower()).strip()
            if role in MEASURES and (_NOT_A_TOTAL & set(words.split()) or "%" in name):
                continue
            for rank, keyword in enumerate(keywords):
                if words == keyword:
                    score = 100 - rank
                elif re.search(rf"\b{re.escape(keyword)}\b", words):
                    score = 50 - rank
                else:
                    continue
                if best is None or score > best[0]:
                    best = (score, name)
        if best:
            mapping[role] = best[1]
    return mapping


def mapping_error(mapping: dict[str, str], columns: list[dict]) -> str | None:
    types = {column["name"]: column["type"] for column in columns}
    if len(set(mapping.values())) != len(mapping):
        return "mapping_duplicate"
    for role, name in mapping.items():
        if name not in types:
            return "mapping_unknown_column"
        if types[name] not in allowed_types(role):
            return "mapping_wrong_type"
    return None
