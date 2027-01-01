"""Decision support: rules that turn calculated results into prioritised suggestions.

Each card keeps four things apart: the finding (calculated), the recommendation, the
assumption behind it, and the next actions.
"""

import pandas as pd

from app.services import analytics, insights
from app.services.narrative import Lang, amount, label, money, percent, span

ORDER = {"high": 0, "medium": 1, "low": 2}


def last_year(work: pd.DataFrame) -> dict:
    """The last 12 months against the 12 before, when dates allow it."""
    if "date" not in work or work["date"].notna().sum() == 0:
        return analytics.analyse_roles(work, compare="none")
    end = work["date"].max().normalize()
    start = end + pd.Timedelta(days=1) - pd.DateOffset(months=12)
    return analytics.analyse_roles(work, start.date(), end.date())


def build(work: pd.DataFrame, lang: Lang, currency: str | None) -> list[dict]:
    ar = lang == "ar"
    result: list[dict] = []

    def add(category, priority, finding, advice, assumption, actions, metrics):
        result.append(
            {
                "category": category,
                "priority": priority,
                "finding": finding[ar],
                "recommendation": advice[ar],
                "assumption": assumption[ar],
                "actions": [a[ar] for a in actions],
                "metrics": [{"label": k, "value": v} for k, v in metrics],
            }
        )

    found = insights.find_anomalies(work)["items"]
    for item in [i for i in found if i["kind"] in ("volume_drop", "cost_spike")][:3]:
        place, f = item["place"] or label("all", lang), item["facts"]
        when = span(item["start"], item["end"], lang)
        if item["kind"] == "volume_drop":
            add(
                "risk",
                item["severity"],
                (
                    f"{place}: sales volume was {percent(-f['change'])} below usual, {when}.",
                    f"{place}: حجم المبيعات أقل من المعتاد بنسبة {percent(-f['change'])}، {when}.",
                ),
                (
                    "Find the cause and agree who acts if it happens again.",
                    "ابحث عن السبب وحدد المسؤول عن التصرف إن تكرر.",
                ),
                (
                    "Assumes all sales were recorded.",
                    "بافتراض أن جميع المبيعات مسجلة.",
                ),
                [
                    ("Check stock and opening hours.", "راجع المخزون وساعات العمل."),
                    ("Confirm the records are complete.", "تأكد من اكتمال السجلات."),
                ],
                [
                    (label("rows", lang), f"{f['observed']:.0f} / {f['usual']:.0f}"),
                    (label("revenue", lang), money(f.get("revenue"), currency)),
                ],
            )
        else:
            add(
                "risk",
                item["severity"],
                (
                    f"{place}: costs were {percent(f['change'])} above usual for the same "
                    f"products, {when}.",
                    f"{place}: التكاليف أعلى من المعتاد بنسبة {percent(f['change'])} "
                    f"للمنتجات نفسها، {when}.",
                ),
                (
                    "Review what was booked in this period.",
                    "راجع ما سُجل من مصروفات في هذه الفترة.",
                ),
                (
                    "Assumes expenses were booked in the period they belong to.",
                    "بافتراض أن المصروفات مسجلة في فترتها الصحيحة.",
                ),
                [
                    ("Match expenses to supplier invoices.", "طابق المصروفات مع فواتير الموردين."),
                    ("Set an alert for the next time.", "أضف تنبيهًا للمرة القادمة."),
                ],
                [
                    (label("expenses", lang), money(f.get("expenses"), currency)),
                    (label("revenue", lang), money(f.get("revenue"), currency)),
                ],
            )

    for item in [i for i in found if i["kind"] == "excess_cost"][:2]:
        f = item["facts"]
        add(
            "cost",
            "medium",
            (
                f"{item['place']}: costs are {percent(f['change'])} higher than elsewhere "
                "for the same products.",
                f"{item['place']}: التكاليف أعلى بنسبة {percent(f['change'])} "
                "من بقية المواقع للمنتجات نفسها.",
            ),
            (
                "Compare its costs with a cheaper location and renegotiate the largest item.",
                "قارن تكاليفها بموقع أرخص وأعد التفاوض على البند الأكبر.",
            ),
            (
                "Assumes part of the gap can be avoided. Some may be unavoidable, like distance.",
                "بافتراض أن جزءًا من الفرق يمكن تجنبه. بعضه قد يكون لازمًا، كبُعد الموقع.",
            ),
            [
                ("List its five largest cost items.", "احصر أكبر خمسة بنود تكلفة."),
                ("Ask for competing supplier quotes.", "اطلب عروضًا من موردين منافسين."),
            ],
            [("≈", money(f["extra"], currency))],
        )

    year = last_year(work)
    kpis = {k["key"]: k for k in year["kpis"]}
    metric = year["primary"]
    overall = kpis[metric]
    margin = kpis.get("margin", {}).get("value")
    for role in ("category", "region", "product"):
        items = year["breakdowns"].get(role, {}).get("items", [])
        growing = [
            i
            for i in items
            if i["label"] is not None
            and i["change"] is not None
            and overall["change"] is not None
            and i["change"] > max(overall["change"] + 0.05, 0.1)
            and (margin is None or (i.get("margin") or 0) >= margin)
        ]
        if growing:
            best = max(growing, key=lambda i: i["change"])
            add(
                "growth",
                "medium",
                (
                    f"{best['label']} grew {percent(best['change'])} in 12 months, against "
                    f"{percent(overall['change'])} overall, with a margin at or above average.",
                    f"نما {best['label']} بنسبة {percent(best['change'])} خلال 12 شهرًا مقابل "
                    f"{percent(overall['change'])} إجمالًا، بهامش لا يقل عن المتوسط.",
                )
                if margin is not None
                else (
                    f"{best['label']} grew {percent(best['change'])} in 12 months, against "
                    f"{percent(overall['change'])} overall.",
                    f"نما {best['label']} بنسبة {percent(best['change'])} خلال 12 شهرًا مقابل "
                    f"{percent(overall['change'])} إجمالًا.",
                ),
                (
                    "Test more stock or marketing here before expanding.",
                    "جرّب زيادة المخزون أو التسويق هنا قبل التوسع.",
                ),
                (
                    "Assumes demand has not peaked. Past growth does not guarantee more.",
                    "بافتراض أن الطلب لم يبلغ ذروته. النمو السابق لا يضمن استمراره.",
                ),
                [
                    ("Run a small test for four weeks.", "نفّذ تجربة صغيرة لأربعة أسابيع."),
                    ("Compare with a similar group.", "قارن بمجموعة مشابهة."),
                ],
                [
                    (label(metric, lang), amount(metric, best[metric], currency)),
                    *(
                        [(label("margin", lang), percent(best["margin"]))]
                        if best.get("margin") is not None
                        else []
                    ),
                ],
            )
            break

    products = year["breakdowns"].get("product", {}).get("items", [])
    ranked = [p for p in products if p["label"] is not None and p.get("margin") is not None]
    if margin is not None and len(ranked) >= 3:
        worst = min(ranked, key=lambda p: p["margin"])
        if worst["margin"] < margin - 0.05:
            add(
                "performance",
                "medium",
                (
                    f"{worst['label']} has a margin of {percent(worst['margin'])}, "
                    f"against {percent(margin)} overall.",
                    f"هامش {worst['label']} هو {percent(worst['margin'])} "
                    f"مقابل {percent(margin)} إجمالًا.",
                ),
                (
                    "Review its price and supplier cost, or sell it with higher-margin items.",
                    "راجع سعره وتكلفة مورده، أو بِعه مع منتجات أعلى هامشًا.",
                ),
                (
                    "Assumes customers accept a small price change.",
                    "بافتراض تقبّل العملاء لتغيير بسيط في السعر.",
                ),
                [
                    ("Compare competitor prices.", "قارن أسعار المنافسين."),
                    ("Test a bundle in one branch.", "جرّب حزمة منتجات في فرع واحد."),
                ],
                [
                    (label("revenue", lang), money(worst.get("revenue"), currency)),
                    (label("profit", lang), money(worst.get("profit"), currency)),
                ],
            )

    regions = year["breakdowns"].get("region", {}).get("items", [])
    moving = [r for r in regions if r["label"] is not None and r["change"] is not None]
    if len(moving) >= 3 and overall["change"] is not None:
        slow = min(moving, key=lambda r: r["change"])
        if slow["change"] < overall["change"] - 0.03:
            add(
                "performance",
                "high" if slow["change"] < -0.1 else "low",
                (
                    f"{slow['label']} changed by {percent(slow['change'], True)} in 12 months, "
                    f"the weakest region. Overall: {percent(overall['change'], True)}.",
                    f"تغيّرت {slow['label']} بنسبة {percent(slow['change'], True)} خلال 12 شهرًا، "
                    f"وهي أضعف منطقة. الإجمالي: {percent(overall['change'], True)}.",
                ),
                (
                    "Learn what the faster regions do differently.",
                    "اعرف ما تفعله المناطق الأسرع نموًا بشكل مختلف.",
                ),
                (
                    "Assumes regions have similar growth potential.",
                    "بافتراض تقارب فرص النمو بين المناطق.",
                ),
                [
                    ("Compare product mix and offers.", "قارن تشكيلة المنتجات والعروض."),
                    ("Meet the regional manager.", "اجتمع مع مدير المنطقة."),
                ],
                [(label(metric, lang), amount(metric, slow[metric], currency))],
            )

    total = overall["value"]
    for role in ("product", "region"):
        items = year["breakdowns"].get(role, {}).get("items", [])
        if total and total > 0 and len(items) >= 3 and items[0]["label"] is not None:
            share = (items[0][metric] or 0) / total
            if share > 0.4:
                add(
                    "risk",
                    "medium",
                    (
                        f"{items[0]['label']} brings in {percent(share)} of "
                        f"{label(metric, 'en').lower()}.",
                        f"يمثل {items[0]['label']} نسبة {percent(share)} من {label(metric, 'ar')}.",
                    ),
                    (
                        "Reduce dependence on one source.",
                        "قلّل الاعتماد على مصدر واحد.",
                    ),
                    (
                        "Assumes a problem there would not be offset elsewhere.",
                        "بافتراض أن أي مشكلة فيه لن يعوضها غيره.",
                    ),
                    [("Plan for a 20% fall there.", "ضع خطة لانخفاض 20% فيه.")],
                    [(label(metric, lang), amount(metric, items[0][metric], currency))],
                )
    result.sort(key=lambda card: ORDER[card["priority"]])
    return result
