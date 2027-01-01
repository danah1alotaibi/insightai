"""Every sentence the backend writes, in English and Arabic.

Facts (numbers that were calculated) and hypotheses (things to check) are always separate.
"""

from datetime import date
from typing import Literal

Lang = Literal["en", "ar"]

LABELS = {
    "revenue": ("Revenue", "الإيرادات"),
    "expenses": ("Expenses", "المصروفات"),
    "profit": ("Net profit", "صافي الربح"),
    "units": ("Units sold", "الوحدات المباعة"),
    "margin": ("Profit margin", "هامش الربح"),
    "rows": ("Records", "السجلات"),
    "cost": ("Cost compared with revenue", "التكلفة مقارنة بالإيراد"),
    "product": ("Product", "المنتج"),
    "category": ("Category", "الفئة"),
    "region": ("Region", "المنطقة"),
    "branch": ("Branch", "الفرع"),
    "department": ("Department", "القسم"),
    "segment": ("Customer segment", "شريحة العملاء"),
    "high": ("High", "عالية"),
    "medium": ("Medium", "متوسطة"),
    "low": ("Low", "منخفضة"),
    "baseline": ("Simple weekday average", "متوسط بسيط لأيام الأسبوع"),
    "ridge": ("Ridge regression", "انحدار Ridge"),
    "ridge_yearly": ("Ridge regression with yearly pattern", "انحدار Ridge مع نمط سنوي"),
    "boosting": ("Gradient boosting", "Gradient boosting"),
    "unspecified": ("Not specified", "غير محدد"),
    "all": ("the whole business", "النشاط كاملًا"),
}


def label(key: str, lang: Lang) -> str:
    return LABELS[key][lang == "ar"] if key in LABELS else key


def group(name: str | None, lang: Lang) -> str:
    return label("unspecified", lang) if name is None else name


def money(value: float | None, currency: str | None) -> str:
    if value is None:
        return "–"
    return f"{value:,.0f}{' ' + currency if currency else ''}"


def amount(metric: str, value: float | None, currency: str | None) -> str:
    if value is None:
        return "–"
    if metric == "margin":
        return percent(value)
    return money(value, currency if metric in ("revenue", "expenses", "profit") else None)


def percent(value: float, signed: bool = False) -> str:
    # The invisible mark keeps the sign and % on the correct side inside Arabic text.
    return f"\u200e{value * 100:{'+' if signed else ''}.1f}%"


def span(start: str | None, end: str | None, lang: Lang) -> str:
    if not start:
        return ""
    first, last = date.fromisoformat(start), date.fromisoformat(end or start)
    if lang == "ar":
        text = f"{first:%Y/%m/%d}"
        return text if first == last else f"من {text} إلى {last:%Y/%m/%d}"
    text = f"{first.day} {first:%b %Y}"
    return text if first == last else f"{text} to {last.day} {last:%b %Y}"


# kind -> (title, hypotheses, steps), each as (English, Arabic)
_ANOMALY = {
    "transaction": (
        ("Unusual transaction", "عملية غير معتادة"),
        [
            ("A genuine large order.", "طلب كبير حقيقي."),
            ("A typing mistake in the quantity or amount.", "خطأ في إدخال الكمية أو المبلغ."),
            ("A return, refund or duplicate entry.", "إرجاع أو استرداد أو إدخال مكرر."),
        ],
        [
            (
                "Compare the record with the original invoice.",
                "قارن السجل بالفاتورة الأصلية.",
            ),
            ("Ask the branch whether the order was real.", "اسأل الفرع هل الطلب حقيقي."),
        ],
    ),
    "volume_drop": (
        ("Sudden drop in sales volume", "انخفاض مفاجئ في حجم المبيعات"),
        [
            ("A branch closed or worked fewer hours.", "إغلاق فرع أو تقليل ساعات عمله."),
            ("Products were out of stock.", "نفاد المخزون."),
            ("Records were not uploaded completely.", "عدم اكتمال رفع السجلات."),
        ],
        [
            ("Check opening hours and stock for these dates.", "راجع ساعات العمل والمخزون."),
            ("Confirm that all sales were recorded.", "تأكد من تسجيل جميع المبيعات."),
        ],
    ),
    "volume_surge": (
        ("Sudden rise in sales volume", "ارتفاع مفاجئ في حجم المبيعات"),
        [
            ("A season, holiday or promotion.", "موسم أو إجازة أو عرض ترويجي."),
            ("Records were entered twice.", "إدخال السجلات مرتين."),
        ],
        [
            ("Check the promotion calendar.", "راجع جدول العروض."),
            ("If it was real, plan stock for the next one.", "إن كان حقيقيًا فخطط للمخزون."),
        ],
    ),
    "cost_spike": (
        ("Unusually high costs", "تكاليف مرتفعة بشكل غير معتاد"),
        [
            ("A supplier raised prices.", "رفع المورد أسعاره."),
            ("A one-off cost was booked in this period.", "تسجيل تكلفة لمرة واحدة."),
            ("Expenses were entered twice.", "إدخال المصروفات مرتين."),
        ],
        [
            ("Review supplier invoices for these dates.", "راجع فواتير الموردين لهذه الفترة."),
            ("Check for duplicate expense entries.", "ابحث عن مصروفات مكررة."),
        ],
    ),
    "excess_cost": (
        ("Persistently higher costs", "تكاليف أعلى بشكل مستمر"),
        [
            ("Higher transport, rent or staffing costs.", "ارتفاع تكاليف النقل أو الإيجار."),
            ("Less favourable supplier terms.", "شروط موردين أقل ملاءمة."),
        ],
        [
            (
                "Compare its cost items with a lower-cost location.",
                "قارن بنود تكلفتها بموقع أقل تكلفة.",
            ),
            ("Review supplier and transport contracts.", "راجع عقود الموردين والنقل."),
        ],
    ),
}


def describe_anomaly(item: dict, lang: Lang, currency: str | None) -> dict:
    ar = lang == "ar"
    title, hypotheses, steps = _ANOMALY[item["kind"]]
    f = item["facts"]
    facts: list[str] = []
    if item["kind"] == "transaction":
        name = label(f["reason"], lang)
        times = f["times"]
        if times >= 1:
            facts.append(
                f"{name}: {times:.1f} أضعاف المعتاد في العمليات المشابهة"
                if ar
                else f"{name}: {times:.1f} times the usual for similar sales"
            )
        else:
            facts.append(
                f"{name}: {percent(times)} فقط من المعتاد في العمليات المشابهة"
                if ar
                else f"{name}: only {percent(times)} of the usual for similar sales"
            )
        if f.get("product"):
            facts.append(f"{label('product', lang)}: {f['product']}")
        for metric in ("revenue", "expenses", "units"):
            if f.get(metric) is not None:
                facts.append(f"{label(metric, lang)}: {amount(metric, f[metric], currency)}")
        facts.append(f"{'رقم الصف' if ar else 'Row'}: {item['row']}")
    elif item["kind"] in ("volume_drop", "volume_surge"):
        facts.append(
            f"{f['observed']:.0f} سجل أسبوعيًا مقابل {f['usual']:.0f} في الأسابيع الثمانية السابقة"
            f" ({percent(f['change'], True)})"
            if ar
            else f"{f['observed']:.0f} records a week against a usual {f['usual']:.0f}"
            f" in the eight weeks before ({percent(f['change'], True)})"
        )
        if f.get("revenue") is not None:
            facts.append(f"{label('revenue', lang)}: {money(f['revenue'], currency)}")
    elif item["kind"] == "cost_spike":
        facts.append(
            f"التكلفة مقارنة بالإيراد أعلى بنسبة {percent(f['change'])} من المعتاد للمنتجات نفسها"
            if ar
            else f"Costs compared with revenue were {percent(f['change'])} above the usual level"
            " for the same products"
        )
        facts.append(f"{label('expenses', lang)}: {money(f.get('expenses'), currency)}")
        facts.append(f"{label('revenue', lang)}: {money(f.get('revenue'), currency)}")
    else:
        facts.append(
            f"التكاليف أعلى بنسبة {percent(f['change'])} من بقية المواقع للمنتجات نفسها"
            if ar
            else f"Costs are {percent(f['change'])} higher than elsewhere for the same products"
        )
        facts.append(
            f"يعادل ذلك نحو {money(f['extra'], currency)} في كامل البيانات"
            if ar
            else f"That is about {money(f['extra'], currency)} over the whole dataset"
        )
    place = item["place"]
    return {
        **{k: item[k] for k in ("kind", "severity", "place", "start", "end")},
        "row": item.get("row"),
        "title": title[ar] + (f" – {place}" if place else ""),
        "when": span(item["start"], item["end"], lang),
        "facts": facts,
        "hypotheses": [h[ar] for h in hypotheses],
        "steps": [s[ar] for s in steps],
    }
