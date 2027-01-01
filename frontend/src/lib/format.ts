import type { Lang } from "@/i18n/translations";
import type { Metric } from "./api";

/** Arabic text with Latin digits and Gregorian dates, matching the charts. */
export const locale = (lang: Lang) => (lang === "ar" ? "ar-SA-u-ca-gregory-nu-latn" : "en-US");

export function formatNumber(value: number | null | undefined, lang: Lang, digits = 2) {
  if (value == null) return "–";
  return value.toLocaleString(locale(lang), { maximumFractionDigits: digits });
}

export function formatMetric(
  metric: Metric,
  value: number | null | undefined,
  lang: Lang,
  currency: string | null,
  compact = false,
) {
  if (value == null) return "–";
  if (metric === "margin")
    return value.toLocaleString(locale(lang), { style: "percent", maximumFractionDigits: 1 });
  const text = value.toLocaleString(
    locale(lang),
    compact && Math.abs(value) >= 10_000
      ? { notation: "compact", maximumFractionDigits: 2 }
      : { maximumFractionDigits: 0 },
  );
  const isMoney = metric === "revenue" || metric === "expenses" || metric === "profit";
  return isMoney && currency ? `${text} ${currency}` : text;
}

/** "+12.3%"; a margin changes in percentage points instead. */
export function formatChange(metric: Metric, change: number, lang: Lang, points: string) {
  const text = Math.abs(change * 100).toLocaleString(locale(lang), { maximumFractionDigits: 1 });
  const sign = change > 0 ? "+" : change < 0 ? "−" : "";
  return metric === "margin" ? `${sign}${text} ${points}` : `${sign}${text}%`;
}

export function formatDate(iso: string, lang: Lang) {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString(locale(lang), {
    dateStyle: "medium",
    timeZone: "UTC",
  });
}

/** First day of the window that ends on `end` and lasts `months` months. */
export function windowStart(end: string, months: number) {
  const next = new Date(`${end}T00:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 1);
  const day = next.getUTCDate();
  next.setUTCDate(1);
  next.setUTCMonth(next.getUTCMonth() - months);
  const lastDay = new Date(Date.UTC(next.getUTCFullYear(), next.getUTCMonth() + 1, 0)).getUTCDate();
  next.setUTCDate(Math.min(day, lastDay));
  return next.toISOString().slice(0, 10);
}
