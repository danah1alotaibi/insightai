"""Writes answers from tool results with fixed sentences, so every number is a real one.

Each part is labelled: fact, hypothesis, action or limit.
"""

from app.services.narrative import Lang, amount, label, money, percent, span

_ERRORS = {
    "metric_missing": (
        "This dataset has no column for {metric}. Set it under Data quality.",
        "لا يوجد في هذه البيانات عمود يمثل {metric}. يمكنك تحديده من صفحة جودة البيانات.",
    ),
    "dimension_missing": (
        "This dataset has no column for {dimension}. Set it under Data quality.",
        "لا يوجد في هذه البيانات عمود يمثل {dimension}. يمكنك تحديده من صفحة جودة البيانات.",
    ),
    "not_enough_data": (
        "There is not enough daily history: {days} days, and {needed} are needed.",
        "البيانات اليومية غير كافية: {days} يومًا، والمطلوب {needed}.",
    ),
    "too_sparse": (
        "More than half of the days have no records, so a daily forecast would be unreliable.",
        "أكثر من نصف الأيام بلا سجلات، لذلك لن يكون التنبؤ اليومي موثوقًا.",
    ),
    "no_comparison_history": (
        "There is no complete earlier period to compare with.",
        "لا توجد فترة سابقة مكتملة للمقارنة.",
    ),
    "no_dates": ("There are no dates to show a trend.", "لا توجد تواريخ لعرض الاتجاه."),
}


def error_text(result: dict, lang: Lang) -> str:
    ar = lang == "ar"
    template = _ERRORS.get(
        result["error"],
        ("This could not be calculated for this dataset.", "تعذر حساب ذلك لهذه البيانات."),
    )[ar]
    names = {k: label(str(result.get(k)), lang) for k in ("metric", "dimension")}
    return template.format(**names, days=result.get("days"), needed=result.get("needed"))


def _part(kind: str, text: str) -> dict:
    return {"kind": kind, "text": text}


def compose(results: list[dict], lang: Lang, currency: str | None) -> list[dict]:
    if not results:
        return [_part("limit", HELP[lang == "ar"])]
    parts: list[dict] = []
    for step in results:
        result = step["result"]
        if "error" in result:
            parts.append(_part("limit", error_text(result, lang)))
        else:
            parts += _WRITERS[step["name"]](result, lang, currency)
    return parts


HELP = (
    "I did not understand that in demo mode. Try: Why did revenue change last month? · Which"
    " products are the most profitable? · Which region is the weakest? · What are the risks?"
    " · What is the expected revenue next quarter?",
    "لم أفهم السؤال في الوضع التجريبي. جرّب: لماذا تغيرت الإيرادات الشهر الماضي؟ · ما المنتجات"
    " الأكثر ربحية؟ · ما أضعف منطقة؟ · ما المخاطر؟ · ما الإيرادات المتوقعة للربع القادم؟",
)


def _period(result: dict, lang: Lang) -> str:
    period = result.get("period")
    if not period:
        return "كل البيانات" if lang == "ar" else "All data"
    return span(period["start"], period["end"], lang)


def _where(result: dict) -> str:
    values = list(result.get("filters", {}).values())
    return f" ({', '.join(values)})" if values else ""


def _summary(r, lang, currency):
    ar = lang == "ar"
    metrics = ("، " if ar else ", ").join(label(m, lang) for m in r["metrics"])
    lines = [
        f"{r['rows']:,} سجل. المؤشرات المتاحة: {metrics or '–'}."
        if ar
        else f"{r['rows']:,} records. Available metrics: {metrics or '–'}."
    ]
    if r["first_date"]:
        lines.append(
            ("الفترة: " if ar else "Period: ") + span(r["first_date"], r["last_date"], lang)
        )
    for role, info in r["groups"].items():
        more = "…" if info["count"] > 4 else ""
        names = ", ".join(info["examples"][:4])
        lines.append(f"{label(role, lang)}: {info['count']} ({names}{more})")
    return [_part("fact", "\n".join(lines))]


def _kpis(r, lang, currency):
    lines = [_period(r, lang) + _where(r)]
    for k in r["kpis"]:
        line = f"{label(k['key'], lang)}: {amount(k['key'], k['value'], currency)}"
        if k["change"] is not None:
            change = percent(k["change"], True)
            if k["key"] == "margin":
                change = change[:-1] + (" نقطة" if lang == "ar" else " points")
            line += f" ({change})"
        lines.append(line)
    return [_part("fact", "\n".join(lines))]


def _rank(r, lang, currency):
    ar = lang == "ar"
    if not r["items"]:
        return [_part("limit", "لا توجد سجلات مطابقة." if ar else "No records match.")]
    order = (
        ("الأقل", "الأعلى")[r["order"] == "highest"]
        if ar
        else ("lowest", "highest")[r["order"] == "highest"]
    )
    metric, dimension = label(r["metric"], lang), label(r["dimension"], lang)
    title = (
        f"{dimension} – {order} في {metric}، {_period(r, lang)}:"
        if ar
        else f"{dimension} with the {order} {metric.lower()}, {_period(r, lang)}:"
    )
    lines = [title]
    for n, item in enumerate(r["items"], 1):
        line = f"{n}. {item['name']}: {amount(r['metric'], item['value'], currency)}"
        if r["metric"] != "margin" and item["margin"] is not None:
            line += f" ({label('margin', lang)} {percent(item['margin'])})"
        lines.append(line)
    return [_part("fact", "\n".join(lines))]


def _compare(r, lang, currency):
    ar = lang == "ar"
    main = next(k for k in r["kpis"] if k["key"] == r["metric"])
    before = span(r["comparison"]["start"], r["comparison"]["end"], lang)
    now, old = (amount(r["metric"], main[k], currency) for k in ("value", "previous"))
    if main["change"] is None:
        return [_part("limit", error_text({"error": "no_comparison_history"}, lang))]
    change = percent(main["change"], True)
    name = label(r["metric"], lang) + _where(r)
    lines = [
        f"{name}: {now} {_period(r, lang)}، مقابل {old} {before} ({change})."
        if ar
        else f"{name}: {now}, {_period(r, lang)}, against {old}, {before} ({change})."
    ]
    for d in r["drivers"]:
        move = f"{'+' if d['change'] > 0 else '−'}{amount(r['metric'], abs(d['change']), currency)}"
        lines.append(
            f"أكبر تغير حسب {label(d['dimension'], lang)}: {d['name']} ({move})"
            if ar
            else f"Largest change by {label(d['dimension'], lang).lower()}: {d['name']} ({move})"
        )
    note = (
        "هذا يبين أين حدث التغير، ولا يثبت سببه."
        if ar
        else "This shows where the change happened. It does not prove why."
    )
    return [_part("fact", "\n".join(lines)), _part("limit", note)]


def _anomalies(r, lang, currency):
    ar = lang == "ar"
    if r["status"] != "ok":
        text = "السجلات قليلة على كشف الشذوذ." if ar else "Too few records to look for anomalies."
        return [_part("limit", text)]
    if not r["items"]:
        text = "لم تُكتشف حالات شاذة في هذه الفترة." if ar else "No anomalies found in this period."
        return [_part("fact", text)]
    lines = [
        f"الحالات الشاذة: {r['total']}، منها {r['high']} عالية الخطورة. الأبرز:"
        if ar
        else f"Anomalies: {r['total']}, of which {r['high']} are high severity. Main ones:"
    ]
    for item in r["items"][:3]:
        lines.append(f"• {item['title']} ({item['when']}): {item['facts'][0]}")
    first = r["items"][0]
    return [
        _part("fact", "\n".join(lines)),
        _part("hypothesis", " ".join(first["hypotheses"])),
        _part("action", " ".join(first["steps"])),
    ]


def _forecast(r, lang, currency):
    ar = lang == "ar"
    total, metric = r["total"], label(r["metric"], lang)
    value, low, high, previous = (
        amount(r["metric"], total[k], currency) for k in ("value", "low", "high", "previous")
    )
    days = span(r["first_day"], r["last_day"], lang)
    fact = (
        f"{metric} المتوقعة {days}: نحو {value}، والمدى المرجح من {low} إلى {high}.\n"
        f"آخر {r['horizon']} يومًا فعليًا: {previous}."
        if ar
        else f"Expected {metric.lower()}, {days}: about {value}, likely between {low} and {high}.\n"
        f"The last {r['horizon']} days were {previous}."
    )
    mae, base = (money(r[k], None) for k in ("test_mae_per_day", "baseline_mae_per_day"))
    limit = (
        f"عند الاختبار على أيام لم يرها النموذج كان متوسط الخطأ اليومي {mae}، مقابل {base} لطريقة"
        " بسيطة. يفترض التنبؤ استمرار الأنماط السابقة."
        if ar
        else f"On days the model had not seen, the average daily error was {mae}, against {base}"
        " for a simple method. The forecast assumes past patterns continue."
    )
    return [_part("fact", fact), _part("limit", limit)]


def _chart(r, lang, currency):
    if "items" in r:
        return _rank(r, lang, currency)
    ar = lang == "ar"
    high, low = r["highest"], r["lowest"]
    first, second = (amount(r["metric"], p["value"], currency) for p in (high, low))
    text = (
        f"{label(r['metric'], lang)}: أعلى شهر {high['month']} ({first})، وأدنى شهر {low['month']}"
        f" ({second})."
        if ar
        else f"{label(r['metric'], lang)}: highest in {high['month']} ({first}), lowest in"
        f" {low['month']} ({second})."
    )
    return [_part("fact", text)]


def _report(r, lang, currency):
    ar = lang == "ar"
    cards = r["recommendations"][:4]
    if not cards:
        text = "لا توجد توصيات تدعمها البيانات." if ar else "No recommendation is supported yet."
        return [_part("limit", text)]
    return [
        _part("fact", "\n".join(f"• {c['finding']}" for c in cards)),
        _part("action", "\n".join(dict.fromkeys(f"• {c['recommendation']}" for c in cards))),
        _part("limit", " ".join(dict.fromkeys(c["assumption"] for c in cards[:2]))),
    ]


_WRITERS = {
    "get_dataset_summary": _summary,
    "calculate_kpis": _kpis,
    "rank_groups": _rank,
    "compare_periods": _compare,
    "detect_anomalies": _anomalies,
    "forecast_metrics": _forecast,
    "generate_chart": _chart,
    "generate_business_report": _report,
}
