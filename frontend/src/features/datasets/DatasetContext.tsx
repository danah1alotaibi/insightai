/** The user's datasets, and which one every page is currently showing. */
import { createContext, useContext, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Alert, Card, Select } from "@/components/ui/primitives";
import { usePreferences } from "@/i18n/preferences";
import { api, type Dataset } from "@/lib/api";
import { useLoad } from "@/lib/useLoad";

interface Datasets {
  items: Dataset[] | null;
  error: ReturnType<typeof useLoad>["error"];
  selected: Dataset | null;
  select: (id: string) => void;
  /** Adds or replaces one dataset after the server changed it. */
  put: (dataset: Dataset) => void;
  remove: (id: string) => void;
  reload: () => void;
}

const Context = createContext<Datasets | null>(null);

export function DatasetProvider({ children }: { children: ReactNode }) {
  const { data, error, reload } = useLoad("datasets", () => api<Dataset[]>("/datasets"));
  const [edited, setEdited] = useState<Dataset[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const items = edited ?? data;

  const value: Datasets = {
    items,
    error,
    reload,
    selected: items?.find((d) => d.id === selectedId) ?? items?.[0] ?? null,
    select: setSelectedId,
    put: (dataset) => {
      const known = items?.some((d) => d.id === dataset.id);
      setEdited(
        known
          ? items!.map((d) => (d.id === dataset.id ? dataset : d))
          : [dataset, ...(items ?? [])],
      );
      setSelectedId(dataset.id);
    },
    remove: (id) => setEdited((items ?? []).filter((d) => d.id !== id)),
  };
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useDatasets() {
  const value = useContext(Context);
  if (!value) throw new Error("useDatasets needs DatasetProvider");
  return value;
}

export function SyntheticBadge() {
  const { t } = usePreferences();
  return (
    <span className="rounded border border-border px-2 py-0.5 text-xs font-medium text-muted">
      {t("syntheticBadge")}
    </span>
  );
}

/** Shows loading, error and empty states, then the picker and the page itself. */
export function WithDataset({ children }: { children: (dataset: Dataset) => ReactNode }) {
  const { t } = usePreferences();
  const { items, error, selected, select, reload } = useDatasets();
  if (error)
    return (
      <div className="space-y-3">
        <Alert>{t(error)}</Alert>
        <Button variant="outline" onClick={reload}>
          {t("retry")}
        </Button>
      </div>
    );
  if (!items) return <p role="status">{t("loading")}</p>;
  if (!selected)
    return (
      <Card className="py-12 text-center">
        <h2 className="font-semibold">{t("noDatasets")}</h2>
        <p className="mb-5 mt-1 text-sm text-muted">{t("noDatasetsHint")}</p>
        <Button asChild>
          <Link to="/app/datasets">{t("goToDatasets")}</Link>
        </Button>
      </Card>
    );
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-full max-w-sm">
          <Select label={t("dataset")} value={selected.id} onChange={(e) => select(e.target.value)}>
            {items.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </Select>
        </div>
        {selected.is_synthetic && (
          <div className="pb-2.5">
            <SyntheticBadge />
          </div>
        )}
      </div>
      <div key={selected.id}>{children(selected)}</div>
    </div>
  );
}

/** Like WithDataset, for pages that need to know what the columns mean. */
export function WithMappedDataset({ children }: { children: (dataset: Dataset) => ReactNode }) {
  const { t } = usePreferences();
  return (
    <WithDataset>
      {(dataset) =>
        Object.keys(dataset.mapping).length ? (
          children(dataset)
        ) : (
          <Card className="space-y-4">
            <p>{t("mapFirst")}</p>
            <Button asChild>
              <Link to="/app/quality">{t("setMapping")}</Link>
            </Button>
          </Card>
        )
      }
    </WithDataset>
  );
}
