import { useState } from "react";
import { ForecastChart } from "@/components/charts";
import { LoadState } from "@/components/LoadState";
import { Card, Note, PageTitle, Select } from "@/components/ui/primitives";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import { api, type Dataset, type Forecast, type Measure, type ModelName } from "@/lib/api";
import { formatMetric, formatNumber } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";

function Result({ forecast, metric, currency }: { forecast: Forecast; metric: Measure; currency: string | null }) {
  const { t, lang } = usePreferences();
  if (forecast.status !== "ok")
    return (
      <Card>
        <p>{t(`fc_${forecast.status}`)}</p>
        {"needed" in forecast && (
          <p className="mt-2 text-sm text-muted">
            {t("daysHave")}: {formatNumber(forecast.days, lang)} · {t("daysNeeded")}:{" "}
            {formatNumber(forecast.needed, lang)}
          </p>
        )}
      </Card>
    );
  const show = (value: number) => formatMetric(metric, value, lang, currency, true);
  const { total } = forecast;
  return (
    <div className="space-y-6">
      <dl className="grid gap-3 sm:grid-cols-3">
        {(
          [
            ["forecastTotal", show(total.value)],
            ["likelyRange", `${show(total.low)} – ${show(total.high)}`],
            ["lastSame", show(total.previous)],
          ] as const
        ).map(([key, value]) => (
          <div key={key} className="rounded-xl border border-border bg-card p-4">
            <dt className="text-sm text-muted">{t(key)}</dt>
            <dd className="mt-1 text-xl font-semibold" data-testid={key}>
              {value}
            </dd>
          </div>
        ))}
      </dl>
      {!forecast.beats_baseline && <Note>{t("beatNot")}</Note>}
      <Card>
        <h2 className="font-semibold">{t("forecastChart")}</h2>
        <p className="text-sm text-muted">{t("zoomNote")}</p>
        <ForecastChart forecast={forecast} metric={metric} currency={currency} />
      </Card>
      <Card>
        <h2 className="font-semibold">{t("modelCheck")}</h2>
        <p className="mb-3 text-sm text-muted">{t("modelText")}</p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-muted">
                <th className="p-2 text-start font-medium">{t("model")}</th>
                {(["validationMae", "testMae", "testRmse"] as const).map((key) => (
                  <th key={key} className="whitespace-nowrap p-2 text-end font-medium">
                    {t(key)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(Object.keys(forecast.scores) as ModelName[]).map((name) => {
                const s = forecast.scores[name];
                return (
                  <tr key={name} className="border-b border-border last:border-0">
                    <th scope="row" className="p-2 text-start font-medium">
                      {t(`m_${name}`)}
                      {name === forecast.model && (
                        <span className="ms-2 text-xs text-primary">({t("chosen")})</span>
                      )}
                    </th>
                    {[s.validation_mae, s.test_mae, s.test_rmse].map((value, i) => (
                      <td key={i} className="p-2 text-end tabular-nums">
                        {formatNumber(value, lang, 0)}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-sm text-muted">
          {t("coverageText")} {formatMetric("margin", forecast.test.coverage, lang, null)}.
        </p>
        <p className="mt-1 text-sm text-muted">{t("forecastLimits")}</p>
      </Card>
    </div>
  );
}

function Content({ dataset }: { dataset: Dataset }) {
  const { t } = usePreferences();
  const has = (role: Measure) => role in dataset.mapping;
  const metrics = (["revenue", "expenses", "profit", "units"] as const).filter(
    (m) => has(m) || (m === "profit" && has("revenue") && has("expenses")),
  );
  const [metric, setMetric] = useState<Measure>(metrics[0] ?? "revenue");
  const [horizon, setHorizon] = useState("30");
  const state = useLoad(`${dataset.id}-${metric}-${horizon}`, async () => ({
    // Kept with the answer, so labels never belong to a different metric than the numbers.
    metric,
    forecast: await api<Forecast>(
      `/datasets/${dataset.id}/forecast?metric=${metric}&horizon=${horizon}`,
    ),
  }));
  return (
    <div className="space-y-6">
      <div className="grid max-w-md grid-cols-2 gap-3">
        <Select label={t("metric")} value={metric} onChange={(e) => setMetric(e.target.value as Measure)}>
          {metrics.map((m) => (
            <option key={m} value={m}>
              {t(m)}
            </option>
          ))}
        </Select>
        <Select label={t("horizon")} value={horizon} onChange={(e) => setHorizon(e.target.value)}>
          {["30", "60", "90"].map((h) => (
            <option key={h} value={h}>
              {h} {t("days")}
            </option>
          ))}
        </Select>
      </div>
      <LoadState state={state}>
        {(data) => <Result forecast={data.forecast} metric={data.metric} currency={dataset.currency} />}
      </LoadState>
    </div>
  );
}

export function Forecasting() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("forecasting")}</PageTitle>
      <WithMappedDataset>{(dataset) => <Content dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
