import { useState, type FormEvent, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Alert, Card, Note, PageTitle, Select } from "@/components/ui/primitives";
import { useDatasets, WithDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import {
  api,
  type Cleaning,
  type ColumnType,
  type Dataset,
  type Dimension,
  type Measure,
  type Profile,
  type Role,
} from "@/lib/api";
import { errorKey } from "@/lib/errors";
import { formatDate, formatMetric, formatNumber } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";

const MEASURES: Measure[] = ["revenue", "expenses", "profit", "units"];
const DIMENSIONS: Dimension[] = ["product", "category", "region", "branch", "department", "segment"];
const ROLES: Role[] = ["date", ...MEASURES, ...DIMENSIONS];
const CURRENCIES = ["SAR", "AED", "KWD", "QAR", "BHD", "OMR", "USD", "EUR", "GBP"];

/** Must agree with allowed_types() in the backend, which has the final word. */
function allowed(role: Role): ColumnType[] {
  if (role === "date") return ["date"];
  if ((MEASURES as Role[]).includes(role)) return ["numeric"];
  return ["category", "text", "identifier"];
}

function SaveForm({
  dataset,
  path,
  body,
  children,
}: {
  dataset: Dataset;
  path: "mapping" | "cleaning";
  body: unknown;
  children: ReactNode;
}) {
  const { t } = usePreferences();
  const { put } = useDatasets();
  const [status, setStatus] = useState<{ ok: boolean; key: Key } | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setStatus(null);
    try {
      put(await api<Dataset>(`/datasets/${dataset.id}/${path}`, "PUT", body));
      setStatus({ ok: true, key: "saved" });
    } catch (e) {
      setStatus({ ok: false, key: errorKey(e) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      {children}
      {status && !status.ok && <Alert>{t(status.key)}</Alert>}
      <div className="flex items-center gap-3">
        <Button type="submit" disabled={busy}>
          {t(path === "mapping" ? "save" : "apply")}
        </Button>
        {status?.ok && (
          <span role="status" className="text-sm text-primary">
            {t(status.key)}
          </span>
        )}
      </div>
    </form>
  );
}

function MappingCard({ dataset }: { dataset: Dataset }) {
  const { t } = usePreferences();
  const [mapping, setMapping] = useState(dataset.mapping);
  const [currency, setCurrency] = useState(dataset.currency ?? "");
  const filled = Object.fromEntries(Object.entries(mapping).filter(([, name]) => name));
  return (
    <Card>
      <h2 className="font-semibold">{t("mapping")}</h2>
      <p className="mb-4 text-sm text-muted">{t("mappingText")}</p>
      <SaveForm dataset={dataset} path="mapping" body={{ mapping: filled, currency: currency || null }}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {ROLES.map((role) => (
            <Select
              key={role}
              label={t(role)}
              value={mapping[role] ?? ""}
              onChange={(e) => setMapping({ ...mapping, [role]: e.target.value })}
            >
              <option value="">{t("notUsed")}</option>
              {dataset.columns
                .filter((c) => allowed(role).includes(c.type))
                .map((c) => (
                  <option key={c.name}>{c.name}</option>
                ))}
            </Select>
          ))}
          <Select label={t("currency")} value={currency} onChange={(e) => setCurrency(e.target.value)}>
            <option value="">{t("noCurrency")}</option>
            {CURRENCIES.map((code) => (
              <option key={code}>{code}</option>
            ))}
          </Select>
        </div>
      </SaveForm>
    </Card>
  );
}

function CleaningCard({ dataset }: { dataset: Dataset }) {
  const { t } = usePreferences();
  const [cleaning, setCleaning] = useState(dataset.cleaning);
  const set = (change: Partial<Cleaning>) => setCleaning({ ...cleaning, ...change });
  return (
    <Card>
      <h2 className="font-semibold">{t("cleaning")}</h2>
      <p className="mb-4 text-sm text-muted">{t("cleaningText")}</p>
      <SaveForm dataset={dataset} path="cleaning" body={cleaning}>
        <label className="flex items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            className="size-4 accent-primary"
            checked={cleaning.drop_duplicates}
            onChange={(e) => set({ drop_duplicates: e.target.checked })}
          />
          {t("dropDuplicates")}
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label={t("numericMissing")}
            value={cleaning.numeric_missing}
            onChange={(e) => set({ numeric_missing: e.target.value as Cleaning["numeric_missing"] })}
          >
            <option value="keep">{t("keep")}</option>
            <option value="drop">{t("dropRows")}</option>
            <option value="median">{t("useMedian")}</option>
          </Select>
          <Select
            label={t("textMissing")}
            value={cleaning.text_missing}
            onChange={(e) => set({ text_missing: e.target.value as Cleaning["text_missing"] })}
          >
            <option value="keep">{t("keep")}</option>
            <option value="label">{t("labelUnknown")}</option>
          </Select>
        </div>
        {cleaning.numeric_missing === "median" && <Note>{t("medianWarning")}</Note>}
      </SaveForm>
    </Card>
  );
}

function Scores({ profile }: { profile: Profile }) {
  const { t, lang } = usePreferences();
  return (
    <>
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {(["overall", "completeness", "uniqueness", "validity"] as const).map((key) => (
          <div key={key} className="rounded-xl border border-border bg-card p-4">
            <dt className="text-sm text-muted">{t(key)}</dt>
            <dd className="mt-1 text-2xl font-semibold">
              {/* Rounded down, so 99.96% never reads as a perfect 100%. */}
              {formatMetric("margin", Math.floor(profile.quality[key] * 1000) / 1000, lang, null)}
            </dd>
            <dd className="mt-1 text-xs text-muted">{t(`${key}Hint`)}</dd>
          </div>
        ))}
      </dl>
      <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
        {(
          [
            ["rowsAfter", profile.rows],
            ["duplicateRows", profile.duplicate_rows],
            ["missingCells", profile.missing_cells],
            ["invalidCells", profile.invalid_cells],
          ] as const
        ).map(([key, value]) => (
          <div key={key} className="flex gap-2">
            <dt className="text-muted">{t(key)}</dt>
            <dd className="font-medium" data-testid={key}>
              {formatNumber(value, lang)}
            </dd>
          </div>
        ))}
      </dl>
    </>
  );
}

function ColumnTable({ profile }: { profile: Profile }) {
  const { t, lang } = usePreferences();
  const summary = ({ stats }: Profile["columns"][number]) => {
    if (stats.top) return stats.top.map((v) => `${v.value} (${formatNumber(v.count, lang)})`).join(" · ");
    if (stats.first) return `${formatDate(stats.first, lang)} – ${formatDate(stats.last!, lang)}`;
    if (stats.min === undefined) return "–";
    return (["min", "median", "mean", "max", "std"] as const)
      .map((key) => `${t(key)} ${formatNumber(stats[key], lang)}`)
      .join(" · ");
  };
  return (
    <Card>
      <h2 className="mb-3 font-semibold">{t("columnDetails")}</h2>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-start text-muted">
              {(["column", "type", "missing", "unique", "summary"] as const).map((key) => (
                <th key={key} className="p-2 text-start font-medium">
                  {t(key)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {profile.columns.map((c) => (
              <tr key={c.name} className="border-b border-border last:border-0">
                <th scope="row" className="p-2 text-start font-medium">
                  <bdi>{c.name}</bdi>
                </th>
                <td className="whitespace-nowrap p-2">{t(`type_${c.type}`)}</td>
                <td className="p-2 tabular-nums">{formatNumber(c.missing, lang)}</td>
                <td className="p-2 tabular-nums">{formatNumber(c.unique, lang)}</td>
                <td className="min-w-64 p-2 text-muted">{summary(c)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

/** A coloured table: every value stays readable, so colour is never the only cue. */
function CorrelationTable({ correlation }: { correlation: NonNullable<Profile["correlation"]> }) {
  const { t, lang } = usePreferences();
  const shade = (value: number | null) =>
    value === null
      ? undefined
      : `color-mix(in srgb, ${value < 0 ? "#c2570c" : "#4a5fc1"} ${Math.round(Math.abs(value) * 40)}%, transparent)`;
  return (
    <Card>
      <h2 className="font-semibold">{t("correlation")}</h2>
      <p className="mb-3 text-sm text-muted">{t("correlationText")}</p>
      <div className="overflow-x-auto">
        <table className="border-separate border-spacing-0.5 text-sm">
          <thead>
            <tr>
              <td />
              {correlation.columns.map((name) => (
                <th key={name} className="p-2 text-xs font-medium text-muted">
                  <bdi>{name}</bdi>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {correlation.values.map((row, i) => (
              <tr key={correlation.columns[i]}>
                <th scope="row" className="p-2 text-start text-xs font-medium text-muted">
                  <bdi>{correlation.columns[i]}</bdi>
                </th>
                {row.map((value, j) => (
                  <td
                    key={correlation.columns[j]}
                    className="min-w-16 rounded p-2 text-center tabular-nums"
                    style={{ backgroundColor: shade(value) }}
                  >
                    <bdi>{formatNumber(value, lang)}</bdi>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function Preview({ profile }: { profile: Profile }) {
  const { t, lang } = usePreferences();
  return (
    <Card>
      <h2 className="mb-3 font-semibold">{t("preview")}</h2>
      <div className="max-h-96 overflow-auto">
        <table className="w-full whitespace-nowrap text-sm">
          <thead className="sticky top-0 bg-card text-muted">
            <tr>
              {profile.columns.map((c) => (
                <th key={c.name} className="border-b border-border p-2 text-start font-medium">
                  <bdi>{c.name}</bdi>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {profile.preview.map((row, i) => (
              <tr key={i} className="border-b border-border last:border-0">
                {row.map((cell, j) => (
                  <td key={j} className="p-2">
                    {cell === null ? (
                      <span className="text-muted">–</span>
                    ) : (
                      <bdi>{typeof cell === "number" ? formatNumber(cell, lang) : cell}</bdi>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function Content({ dataset }: { dataset: Dataset }) {
  const { t } = usePreferences();
  const { data, error, reload } = useLoad(dataset.id + JSON.stringify(dataset.cleaning), () =>
    api<Profile>(`/datasets/${dataset.id}/profile`),
  );
  return (
    <div className="space-y-6">
      {dataset.warnings.map((warning) => (
        <Note key={warning}>{t(`warn_${warning}` as "warn_invalid_values")}</Note>
      ))}
      {error && (
        <div className="space-y-3">
          <Alert>{t(error)}</Alert>
          <Button variant="outline" onClick={reload}>
            {t("retry")}
          </Button>
        </div>
      )}
      {!data && !error && <p role="status">{t("loading")}</p>}
      {data && <Scores profile={data} />}
      <MappingCard dataset={dataset} />
      <CleaningCard dataset={dataset} />
      {data && (
        <>
          <Preview profile={data} />
          <ColumnTable profile={data} />
          {data.correlation && <CorrelationTable correlation={data.correlation} />}
        </>
      )}
    </div>
  );
}

export function Quality() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("quality")}</PageTitle>
      <WithDataset>{(dataset) => <Content dataset={dataset} />}</WithDataset>
    </>
  );
}
