import { LoadState } from "@/components/LoadState";
import { Bullets, Card, LabelledText, LevelBadge, PageTitle } from "@/components/ui/primitives";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import { api, type Dataset, type Recommendation } from "@/lib/api";
import { useLoad } from "@/lib/useLoad";

const CATEGORIES = ["risk", "growth", "cost", "performance"] as const;

function CardView({ card }: { card: Recommendation }) {
  const { t } = usePreferences();
  return (
    <Card className="space-y-3 p-4">
      <LevelBadge level={card.priority}>
        {t("priority")}: {t(`sev_${card.priority}`)}
      </LevelBadge>
      <LabelledText label={t("finding")}>{card.finding}</LabelledText>
      <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {card.metrics.map((m) => (
          <div key={m.label} className="flex gap-2">
            <dt className="text-muted">{m.label}</dt>
            <dd className="font-medium">
              <bdi>{m.value}</bdi>
            </dd>
          </div>
        ))}
      </dl>
      <LabelledText label={t("recommendation")}>{card.recommendation}</LabelledText>
      <LabelledText label={t("nextSteps")}>
        <Bullets items={card.actions} />
      </LabelledText>
      <LabelledText label={t("assumption")}>
        <span className="text-muted">{card.assumption}</span>
      </LabelledText>
    </Card>
  );
}

function Content({ dataset }: { dataset: Dataset }) {
  const { t, lang } = usePreferences();
  const state = useLoad(dataset.id + lang, () =>
    api<Recommendation[]>(`/datasets/${dataset.id}/recommendations?lang=${lang}`),
  );
  return (
    <LoadState state={state}>
      {(cards) => (
        <div className="space-y-8">
          {cards.length === 0 && <Card>{t("noCards")}</Card>}
          {CATEGORIES.filter((c) => cards.some((card) => card.category === c)).map((category) => (
            <section key={category}>
              <h2 className="mb-3 text-lg font-semibold">{t(`cat_${category}`)}</h2>
              <div className="grid items-start gap-3 md:grid-cols-2">
                {cards
                  .filter((card) => card.category === category)
                  .map((card) => (
                    <CardView key={card.finding} card={card} />
                  ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </LoadState>
  );
}

export function Recommendations() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("recommendations")}</PageTitle>
      <p className="-mt-4 mb-6 text-sm text-muted">{t("recommendIntro")}</p>
      <WithMappedDataset>{(dataset) => <Content dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
