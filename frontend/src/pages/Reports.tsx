import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert, Card, PageTitle, Select } from "@/components/ui/primitives";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key, Lang } from "@/i18n/translations";
import { download, type Dataset } from "@/lib/api";
import { errorKey } from "@/lib/errors";

const SECTIONS = ["kpis", "charts", "anomalies", "forecast", "recommendations"] as const;

function Content({ dataset }: { dataset: Dataset }) {
  const { t, lang } = usePreferences();
  const [language, setLanguage] = useState<Lang>(lang);
  const [sections, setSections] = useState<string[]>([...SECTIONS]);
  const [busy, setBusy] = useState<"pdf" | "csv" | null>(null);
  const [error, setError] = useState<Key | null>(null);

  async function run(kind: "pdf" | "csv", action: () => Promise<void>) {
    setBusy(kind);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errorKey(e));
    } finally {
      setBusy(null);
    }
  }

  const pdf = () =>
    run("pdf", () =>
      download(`/datasets/${dataset.id}/report`, `insightai-report-${language}.pdf`, "POST", {
        lang: language,
        sections: SECTIONS.filter((s) => sections.includes(s)),
      }),
    );
  const csv = () =>
    run("csv", () => download(`/datasets/${dataset.id}/export?lang=${lang}`, "insightai-results.csv"));

  return (
    <div className="space-y-6">
      {error && <Alert>{t(error)}</Alert>}
      <div className="grid items-start gap-4 lg:grid-cols-[2fr_1fr]">
        <Card className="space-y-4">
          <div>
            <h2 className="font-semibold">{t("reportTitle")}</h2>
            <p className="text-sm text-muted">{t("reportText")}</p>
          </div>
          <div className="max-w-xs">
            <Select
              label={t("reportLanguage")}
              value={language}
              onChange={(e) => setLanguage(e.target.value as Lang)}
            >
              <option value="en">English</option>
              <option value="ar">العربية</option>
            </Select>
          </div>
          <fieldset>
            <legend className="mb-2 text-sm font-medium">{t("include")}</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {SECTIONS.map((s) => (
                <label key={s} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="size-4 accent-primary"
                    checked={sections.includes(s)}
                    onChange={(e) =>
                      setSections(e.target.checked ? [...sections, s] : sections.filter((x) => x !== s))
                    }
                  />
                  {t(`s_${s}`)}
                </label>
              ))}
            </div>
          </fieldset>
          <Button disabled={busy !== null || sections.length === 0} onClick={pdf}>
            {t(busy === "pdf" ? "creating" : "downloadPdf")}
          </Button>
        </Card>
        <Card className="space-y-4">
          <div>
            <h2 className="font-semibold">{t("exportTitle")}</h2>
            <p className="text-sm text-muted">{t("exportText")}</p>
          </div>
          <Button variant="outline" disabled={busy !== null} onClick={csv}>
            {t(busy === "csv" ? "creating" : "downloadCsv")}
          </Button>
        </Card>
      </div>
    </div>
  );
}

export function Reports() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("reports")}</PageTitle>
      <WithMappedDataset>{(dataset) => <Content dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
