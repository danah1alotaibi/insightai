import { Database, FileUp, Trash2 } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Alert, Card, PageTitle } from "@/components/ui/primitives";
import { SyntheticBadge, useDatasets } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { api, type Dataset } from "@/lib/api";
import { errorKey } from "@/lib/errors";
import { formatDate, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

export function Datasets() {
  const { t, lang } = usePreferences();
  const { items, error: loadError, put, remove, select, reload } = useDatasets();
  const navigate = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<Key | null>(null);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errorKey(e));
    } finally {
      setBusy(false);
    }
  }

  const upload = (file: File | undefined) =>
    file &&
    run(async () => {
      const form = new FormData();
      form.append("file", file);
      put(await api<Dataset>("/datasets/upload", "POST", form));
      navigate("/app/quality"); // check the data before trusting a dashboard
    });

  const loadDemo = () =>
    run(async () => {
      put(await api<Dataset>("/datasets/demo", "POST"));
      navigate("/app/overview");
    });

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    if (!busy) upload(event.dataTransfer.files[0]);
  }

  return (
    <>
      <PageTitle>{t("datasets")}</PageTitle>
      <div className="space-y-6">
        {error && <Alert>{t(error)}</Alert>}
        <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
          <Card
            className={cn("border-dashed text-center", dragging && "border-primary")}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={drop}
          >
            <FileUp className="mx-auto mb-3 text-muted" aria-hidden />
            <p className="font-medium">{t("dropHere")}</p>
            <p className="mx-auto mb-4 mt-1 max-w-md text-sm text-muted">{t("uploadLimits")}</p>
            <input
              ref={input}
              type="file"
              accept=".csv,.xlsx"
              className="sr-only"
              tabIndex={-1}
              aria-label={t("upload")}
              onChange={(e) => {
                upload(e.target.files?.[0]);
                e.target.value = ""; // allows choosing the same file again
              }}
            />
            <Button disabled={busy} onClick={() => input.current?.click()}>
              {busy ? t("uploading") : t("upload")}
            </Button>
          </Card>
          <Card className="flex flex-col justify-between gap-4">
            <div>
              <Database className="mb-3 text-muted" aria-hidden />
              <SyntheticBadge />
              <p className="mt-2 text-sm text-muted">{t("demoText")}</p>
            </div>
            <Button variant="outline" disabled={busy} onClick={loadDemo}>
              {t("loadDemo")}
            </Button>
          </Card>
        </div>

        {loadError && (
          <div className="space-y-3">
            <Alert>{t(loadError)}</Alert>
            <Button variant="outline" onClick={reload}>
              {t("retry")}
            </Button>
          </div>
        )}
        {!items && !loadError && <p role="status">{t("loading")}</p>}
        <ul className="space-y-3">
          {items?.map((d) => (
            <li key={d.id}>
              <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="min-w-0">
                  <p className="flex flex-wrap items-center gap-2 font-medium">
                    <bdi className="break-all">{d.name}</bdi>
                    {d.is_synthetic && <SyntheticBadge />}
                  </p>
                  <p className="text-sm text-muted">
                    {formatNumber(d.row_count, lang)} {t("rows")} · {d.columns.length}{" "}
                    {t("columnsWord")} · {formatDate(d.created_at.slice(0, 10), lang)}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    onClick={() => {
                      select(d.id);
                      navigate("/app/quality");
                    }}
                  >
                    {t("open")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    disabled={busy}
                    aria-label={`${t("delete")}: ${d.name}`}
                    onClick={() => {
                      if (!confirm(t("confirmDelete"))) return;
                      run(async () => {
                        await api(`/datasets/${d.id}`, "DELETE");
                        remove(d.id);
                      });
                    }}
                  >
                    <Trash2 size={18} />
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
        {items?.length === 0 && <p className="text-sm text-muted">{t("noDatasetsHint")}</p>}
      </div>
    </>
  );
}
