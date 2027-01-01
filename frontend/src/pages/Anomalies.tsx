import { useState } from "react";
import { LoadState } from "@/components/LoadState";
import { Button } from "@/components/ui/button";
import { Bullets, Card, LabelledText, LevelBadge, PageTitle, Select } from "@/components/ui/primitives";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import { api, type Anomalies as Result, type Anomaly, type Dataset } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";

const PAGE = 10;
const KINDS = ["k_transaction", "k_period", "k_structure"] as const;
const kindOf = (a: Anomaly) =>
  a.kind === "transaction" ? "k_transaction" : a.kind === "excess_cost" ? "k_structure" : "k_period";

function List({ result }: { result: Result }) {
  const { t, lang } = usePreferences();
  const [level, setLevel] = useState("");
  const [kind, setKind] = useState("");
  const [limit, setLimit] = useState(PAGE);
  if (result.status !== "ok") return <Card>{t("notEnoughRows")}</Card>;
  const items = result.items.filter(
    (a) => (!level || a.severity === level) && (!kind || kindOf(a) === kind),
  );
  return (
    <div className="space-y-4">
      <div className="grid max-w-md grid-cols-2 gap-3">
        <Select label={t("severity")} value={level} onChange={(e) => setLevel(e.target.value)}>
          <option value="">{t("all")}</option>
          {(["high", "medium", "low"] as const).map((l) => (
            <option key={l} value={l}>
              {t(`sev_${l}`)}
            </option>
          ))}
        </Select>
        <Select label={t("kindFilter")} value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">{t("all")}</option>
          {KINDS.map((k) => (
            <option key={k} value={k}>
              {t(k)}
            </option>
          ))}
        </Select>
      </div>
      <p className="text-sm text-muted" data-testid="anomaly-count">
        {formatNumber(items.length, lang)} {t("foundCount")}
      </p>
      {items.length === 0 && <Card>{t("noAnomalies")}</Card>}
      <ul className="space-y-3">
        {items.slice(0, limit).map((a, i) => (
          <li key={`${a.title}-${a.when}-${a.row ?? i}`}>
            <Card className="space-y-3 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold">{a.title}</h2>
                <LevelBadge level={a.severity}>{t(`sev_${a.severity}`)}</LevelBadge>
              </div>
              {a.when && <p className="text-sm text-muted">{a.when}</p>}
              <div className="grid gap-3 md:grid-cols-3">
                <LabelledText label={t("observed")}>
                  <Bullets items={a.facts} />
                </LabelledText>
                <LabelledText label={t("possible")}>
                  <Bullets items={a.hypotheses} />
                </LabelledText>
                <LabelledText label={t("nextSteps")}>
                  <Bullets items={a.steps} />
                </LabelledText>
              </div>
            </Card>
          </li>
        ))}
      </ul>
      {items.length > limit && (
        <Button variant="outline" onClick={() => setLimit(limit + PAGE)}>
          {t("showMore")}
        </Button>
      )}
      <Card>
        <h2 className="font-semibold">{t("howItWorks")}</h2>
        <p className="mt-1 text-sm text-muted">{t("anomalyMethod")}</p>
      </Card>
    </div>
  );
}

function Content({ dataset }: { dataset: Dataset }) {
  const { lang } = usePreferences();
  const state = useLoad(dataset.id + lang, () =>
    api<Result>(`/datasets/${dataset.id}/anomalies?lang=${lang}`),
  );
  return <LoadState state={state}>{(result) => <List result={result} />}</LoadState>;
}

export function Anomalies() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("anomalies")}</PageTitle>
      <p className="-mt-4 mb-6 text-sm text-muted">{t("anomaliesIntro")}</p>
      <WithMappedDataset>{(dataset) => <Content dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
