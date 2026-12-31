import { Database } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert, Card, PageTitle } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { api, type Dataset } from "@/lib/api";
import { errorKey } from "@/lib/errors";

function DatasetList() {
  const { t, lang } = usePreferences();
  const [items, setItems] = useState<Dataset[] | null>(null);
  const [error, setError] = useState<Key | null>(null);

  const load = useCallback(() => {
    setError(null);
    api<Dataset[]>("/datasets")
      .then(setItems)
      .catch((e) => setError(errorKey(e)));
  }, []);
  useEffect(load, [load]);

  if (error)
    return (
      <div className="space-y-3">
        <Alert>{t(error)}</Alert>
        <Button variant="outline" onClick={load}>
          {t("retry")}
        </Button>
      </div>
    );
  if (!items) return <p role="status">{t("loading")}</p>;
  if (items.length === 0)
    return (
      <Card className="flex flex-col items-center py-12 text-center">
        <Database className="mb-3 text-muted" aria-hidden />
        <h2 className="font-semibold">{t("noDatasets")}</h2>
        <p className="mt-1 text-sm text-muted">{t("noDatasetsText")}</p>
      </Card>
    );
  return (
    <ul className="space-y-3">
      {items.map((d) => (
        <li key={d.id}>
          <Card className="flex justify-between gap-4 py-4">
            <span className="font-medium">{d.name}</span>
            <span className="text-muted">
              {d.row_count.toLocaleString(lang)} {t("rows")}
            </span>
          </Card>
        </li>
      ))}
    </ul>
  );
}

export function Datasets() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("datasets")}</PageTitle>
      <DatasetList />
    </>
  );
}

export function Overview() {
  const { t } = usePreferences();
  const { user } = useAuth();
  return (
    <>
      <PageTitle>
        {t("welcome")}, {user?.full_name}
      </PageTitle>
      <DatasetList />
    </>
  );
}
