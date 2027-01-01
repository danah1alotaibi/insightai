import { useState } from "react";
import { BreakdownChart, MonthlyChart } from "@/components/charts";
import { Button } from "@/components/ui/button";
import { Alert, Card, Field, Note, PageTitle, Select } from "@/components/ui/primitives";
import { KpiCards } from "@/features/analytics/KpiCards";
import { metricKey } from "@/features/analytics/labels";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import {
  api,
  type Analytics as Result,
  type Dataset,
  type Dimension,
  type Metric,
  type Options,
} from "@/lib/api";
import { formatChange, formatDate, formatMetric, windowStart } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";
import { cn } from "@/lib/utils";

const PRESETS = { last3: 3, last6: 6, last12: 12, allTime: 0 } as const;
type Preset = keyof typeof PRESETS | "custom";
const COMPARE = ["previous_period", "previous_year", "none"] as const;

function Dashboard({ dataset, options }: { dataset: Dataset; options: Options }) {
  const { t, lang } = usePreferences();
  const { date_min: min, date_max: max } = options;
  const [preset, setPreset] = useState<Preset>("last12");
  const [custom, setCustom] = useState({ start: min ?? "", end: max ?? "" });
  const [compare, setCompare] = useState<(typeof COMPARE)[number]>("previous_period");
  const [chosen, setChosen] = useState<Partial<Record<Dimension, string>>>({});

  const range =
    preset === "custom"
      ? { start: custom.start || null, end: custom.end || null }
      : max && PRESETS[preset]
        ? { start: windowStart(max, PRESETS[preset]), end: max }
        : {};
  const badRange = Boolean(range.start && range.end && range.start > range.end);
  const filters = Object.fromEntries(
    Object.entries(chosen)
      .filter(([, value]) => value)
      .map(([role, value]) => [role, [value]]),
  );
  const body = { ...(badRange ? {} : range), filters, compare };
  const { data, error, busy, reload } = useLoad(JSON.stringify(body), () =>
    api<Result>(`/datasets/${dataset.id}/analytics`, "POST", body),
  );

  return (
    <div className="space-y-6">
      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {max && (
            <>
              <Select
                label={t("period")}
                value={preset}
                onChange={(e) => setPreset(e.target.value as Preset)}
              >
                {[...Object.keys(PRESETS), "custom"].map((key) => (
                  <option key={key} value={key}>
                    {t(key as Preset)}
                  </option>
                ))}
              </Select>
              {preset === "custom" &&
                (["start", "end"] as const).map((side) => (
                  <Field
                    key={side}
                    label={t(side === "start" ? "from" : "to")}
                    type="date"
                    min={min!}
                    max={max}
                    value={custom[side]}
                    onChange={(e) => setCustom({ ...custom, [side]: e.target.value })}
                  />
                ))}
              <Select
                label={t("compareWith")}
                value={compare}
                onChange={(e) => setCompare(e.target.value as typeof compare)}
              >
                {COMPARE.map((key) => (
                  <option key={key} value={key}>
                    {t(key)}
                  </option>
                ))}
              </Select>
            </>
          )}
          {(Object.entries(options.dimensions) as [Dimension, string[]][]).map(([role, values]) => (
            <Select
              key={role}
              label={t(role)}
              value={chosen[role] ?? ""}
              onChange={(e) => setChosen({ ...chosen, [role]: e.target.value })}
            >
              <option value="">{t("all")}</option>
              {values.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </Select>
          ))}
          <Button
            variant="outline"
            className="self-end"
            onClick={() => {
              setPreset("last12");
              setCompare("previous_period");
              setChosen({});
            }}
          >
            {t("reset")}
          </Button>
        </div>
      </Card>

      {badRange && <Alert>{t("errInvalid")}</Alert>}
      {error && (
        <div className="space-y-3">
          <Alert>{t(error)}</Alert>
          <Button variant="outline" onClick={reload}>
            {t("retry")}
          </Button>
        </div>
      )}
      {!data && !error && <p role="status">{t("loading")}</p>}
      {data && !badRange && (
        // Old numbers stay visible but dimmed while new ones load.
        <div className={cn("space-y-6 transition-opacity", busy && "opacity-50")} aria-busy={busy}>
          <Results data={data} dataset={dataset} lang={lang} />
        </div>
      )}
    </div>
  );
}

function Results({ data, dataset, lang }: { data: Result; dataset: Dataset; lang: "en" | "ar" }) {
  const { t } = usePreferences();
  if (!data.kpis.find((k) => k.key === "rows")?.value)
    return <Card className="py-12 text-center">{t("noResults")}</Card>;
  return (
    <>
      {data.period && (
        <p className="text-sm text-muted">
          {formatDate(data.period.start, lang)} – {formatDate(data.period.end, lang)}
          {data.comparison &&
            ` ${t("versus")} ${formatDate(data.comparison.start, lang)} – ${formatDate(data.comparison.end, lang)}`}
        </p>
      )}
      <KpiCards kpis={data.kpis} currency={dataset.currency} />
      {data.notes.map((note) => (
        <Note key={note}>{t(`note_${note}` as "note_missing_measures")}</Note>
      ))}
      {data.monthly.length > 0 && (
        <Card>
          <h2 className="font-semibold">{t("monthly")}</h2>
          {data.monthly.some((m) => m.partial) && (
            <p className="text-sm text-muted">{t("monthlyText")}</p>
          )}
          <MonthlyChart monthly={data.monthly} primary={data.primary} currency={dataset.currency} />
        </Card>
      )}
      <Breakdowns data={data} currency={dataset.currency} />
    </>
  );
}

function Breakdowns({ data, currency }: { data: Result; currency: string | null }) {
  const { t, lang } = usePreferences();
  const roles = Object.keys(data.breakdowns) as Dimension[];
  const [picked, setPicked] = useState<Dimension | null>(null);
  const role = picked && roles.includes(picked) ? picked : (roles.find((r) => r === "region") ?? roles[0]);
  if (!role) return null;
  const { items, total_groups } = data.breakdowns[role]!;
  const metrics = (["revenue", "expenses", "profit", "margin", "units", "rows"] as Metric[]).filter(
    (m) => items.some((item) => item[m] != null),
  );
  const total = data.kpis.find((k) => k.key === data.primary)?.value;

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <h2 className="me-2 font-semibold">{t("performanceBy")}</h2>
        {roles.map((r) => (
          <Button
            key={r}
            variant={r === role ? "default" : "outline"}
            className="h-8 px-3"
            aria-pressed={r === role}
            onClick={() => setPicked(r)}
          >
            {t(r)}
          </Button>
        ))}
      </div>
      <p className="text-sm text-muted">
        {t(metricKey(data.primary))}
        {currency && data.primary !== "units" && data.primary !== "rows" && ` (${currency})`}
        {total_groups > items.length &&
          ` · ${t("showingTop")} ${items.length} ${t("of")} ${total_groups}`}
      </p>
      <BreakdownChart items={items} primary={data.primary} dimension={role} />
      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-muted">
              <th className="p-2 text-start font-medium">{t(role)}</th>
              {metrics.map((m) => (
                <th key={m} className="whitespace-nowrap p-2 text-end font-medium">
                  {t(metricKey(m))}
                </th>
              ))}
              <th className="p-2 text-end font-medium">{t("share")}</th>
              <th className="p-2 text-end font-medium">{t("change")}</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.label ?? ""} className="border-b border-border last:border-0">
                <th scope="row" className="p-2 text-start font-medium">
                  <bdi>{item.label ?? t("unspecified")}</bdi>
                </th>
                {metrics.map((m) => (
                  <td key={m} className="whitespace-nowrap p-2 text-end tabular-nums">
                    <bdi>{formatMetric(m, item[m], lang, null)}</bdi>
                  </td>
                ))}
                <td className="p-2 text-end tabular-nums">
                  <bdi>
                    {total && total > 0
                      ? formatMetric("margin", (item[data.primary] ?? 0) / total, lang, null)
                      : "–"}
                  </bdi>
                </td>
                <td className="p-2 text-end tabular-nums">
                  <bdi>
                    {item.change == null ? "–" : formatChange(data.primary, item.change, lang, "")}
                  </bdi>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function LoadOptions({ dataset }: { dataset: Dataset }) {
  const { t } = usePreferences();
  const { data, error } = useLoad(dataset.id, () =>
    api<Options>(`/datasets/${dataset.id}/options`),
  );
  if (error) return <Alert>{t(error)}</Alert>;
  if (!data) return <p role="status">{t("loading")}</p>;
  return <Dashboard dataset={dataset} options={data} />;
}

export function Analytics() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("analytics")}</PageTitle>
      <WithMappedDataset>{(dataset) => <LoadOptions dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
