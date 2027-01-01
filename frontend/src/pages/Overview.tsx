import { Link } from "react-router-dom";
import { MonthlyChart } from "@/components/charts";
import { Button } from "@/components/ui/button";
import { Alert, Card, Note, PageTitle } from "@/components/ui/primitives";
import { KpiCards } from "@/features/analytics/KpiCards";
import { useAuth } from "@/features/auth/AuthContext";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import { api, type Analytics, type Dataset, type Options } from "@/lib/api";
import { formatDate, windowStart } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";

/** The last 12 months of the data, compared with the 12 before. */
function Summary({ dataset }: { dataset: Dataset }) {
  const { t, lang } = usePreferences();
  const { data, error } = useLoad(dataset.id, async () => {
    const { date_max } = await api<Options>(`/datasets/${dataset.id}/options`);
    const period = date_max ? { start: windowStart(date_max, 12), end: date_max } : {};
    return api<Analytics>(`/datasets/${dataset.id}/analytics`, "POST", period);
  });

  if (error) return <Alert>{t(error)}</Alert>;
  if (!data) return <p role="status">{t("loading")}</p>;
  return (
    <div className="space-y-6">
      {data.period && (
        <p className="text-sm text-muted">
          {formatDate(data.period.start, lang)} – {formatDate(data.period.end, lang)}
        </p>
      )}
      <KpiCards kpis={data.kpis} currency={dataset.currency} />
      {data.monthly.length > 0 && (
        <Card>
          <h2 className="font-semibold">{t("monthly")}</h2>
          <MonthlyChart monthly={data.monthly} primary={data.primary} currency={dataset.currency} />
        </Card>
      )}
      {data.notes.map((note) => (
        <Note key={note}>{t(`note_${note}` as "note_missing_measures")}</Note>
      ))}
      <Button asChild variant="outline">
        <Link to="/app/analytics">{t("seeAnalytics")}</Link>
      </Button>
    </div>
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
      <WithMappedDataset>{(dataset) => <Summary dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
