import { usePreferences } from "@/i18n/preferences";
import type { Kpi } from "@/lib/api";
import { formatChange, formatMetric } from "@/lib/format";
import { metricKey } from "./labels";

export function KpiCards({ kpis, currency }: { kpis: Kpi[]; currency: string | null }) {
  const { t, lang } = usePreferences();
  return (
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-3">
      {kpis.map(({ key, value, previous, change }) => (
        <div key={key} className="rounded-xl border border-border bg-card p-4" data-testid={`kpi-${key}`}>
          <dt className="text-sm text-muted">{t(metricKey(key))}</dt>
          <dd
            className="mt-1 text-xl font-semibold sm:text-2xl"
            title={formatMetric(key, value, lang, currency)}
          >
            {formatMetric(key, value, lang, currency, true)}
          </dd>
          <dd className="mt-1 text-xs text-muted">
            {change == null ? (
              t("noChange")
            ) : (
              <>
                {/* No red or green: a rise in expenses is not automatically good or bad. */}
                <bdi className="font-medium text-foreground">
                  {formatChange(key, change, lang, t("points"))}
                </bdi>{" "}
                {t("versus")} <bdi>{formatMetric(key, previous, lang, currency, true)}</bdi>
              </>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
