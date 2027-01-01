import { Send } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { AnswerChart } from "@/components/charts";
import { Button } from "@/components/ui/button";
import { Alert, Card, LabelledText, Note, PageTitle } from "@/components/ui/primitives";
import { WithMappedDataset } from "@/features/datasets/DatasetContext";
import { usePreferences } from "@/i18n/preferences";
import { translations, type Key } from "@/i18n/translations";
import { api, type Answer, type Dataset } from "@/lib/api";
import { errorKey } from "@/lib/errors";

interface Turn {
  question: string;
  answer?: Answer;
  error?: Key;
}

function AnswerView({ answer }: { answer: Answer }) {
  const { t } = usePreferences();
  return (
    <Card className="space-y-3 p-4" data-testid="answer">
      <div dir={answer.lang === "ar" ? "rtl" : "ltr"} className="space-y-3">
        {answer.parts.map((part, i) => (
          // Labels follow the language of the answer, not of the screen.
          <LabelledText key={i} label={translations[answer.lang][`p_${part.kind}`]}>
            <p className="whitespace-pre-line leading-relaxed">{part.text}</p>
          </LabelledText>
        ))}
      </div>
      {answer.charts.map((chart, i) => (
        <AnswerChart key={i} chart={chart} />
      ))}
      {answer.notice && <Note>{t(`n_${answer.notice}`)}</Note>}
      <p className="text-xs text-muted">
        {t(answer.mode === "demo" ? "demoMode" : "llmMode")}
        {answer.steps.length > 0 && (
          <>
            {" · "}
            {t("toolsUsed")}: <bdi>{[...new Set(answer.steps.map((s) => s.tool))].join(", ")}</bdi>
          </>
        )}
      </p>
    </Card>
  );
}

function Chat({ dataset }: { dataset: Dataset }) {
  const { t } = usePreferences();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);

  async function ask(question: string) {
    if (!question.trim() || busy) return;
    const history = turns
      .filter((turn) => turn.answer)
      .slice(-3)
      .flatMap((turn) => [
        { role: "user", content: turn.question },
        { role: "assistant", content: turn.answer!.parts.map((p) => p.text).join("\n").slice(0, 4000) },
      ]);
    setTurns([...turns, { question }]);
    setText("");
    setBusy(true);
    let result: Partial<Turn>;
    try {
      result = { answer: await api<Answer>(`/datasets/${dataset.id}/ask`, "POST", { question, history }) };
    } catch (e) {
      result = { error: errorKey(e) };
    }
    setTurns((all) => all.map((turn, i) => (i === all.length - 1 ? { ...turn, ...result } : turn)));
    setBusy(false);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    ask(text);
  }

  return (
    <div className="space-y-4">
      {turns.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {(["q1", "q2", "q3", "q4"] as const).map((key) => (
            <Button key={key} variant="outline" className="h-auto min-h-10 py-2" onClick={() => ask(t(key))}>
              {t(key)}
            </Button>
          ))}
        </div>
      )}
      <div className="space-y-4" aria-live="polite">
        {turns.map((turn, i) => (
          <div key={i} className="space-y-3">
            <div className="ms-auto w-fit max-w-[85%] rounded-xl bg-sidebar px-4 py-2 text-sm text-white">
              <p dir="auto">{turn.question}</p>
            </div>
            {turn.answer && <AnswerView answer={turn.answer} />}
            {turn.error && <Alert>{t(turn.error)}</Alert>}
            {!turn.answer && !turn.error && <p className="text-sm text-muted">{t("thinking")}</p>}
          </div>
        ))}
      </div>
      <form
        onSubmit={submit}
        className="sticky bottom-0 flex gap-2 border-t border-border bg-background py-3"
      >
        <input
          dir="auto"
          aria-label={t("askPlaceholder")}
          placeholder={t("askPlaceholder")}
          className="h-10 min-w-0 flex-1 rounded-md border border-border bg-card px-3 text-sm"
          maxLength={500}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <Button type="submit" disabled={busy || !text.trim()}>
          <Send size={16} className="rtl:-scale-x-100" aria-hidden />
          {t("send")}
        </Button>
      </form>
      <div ref={end} />
    </div>
  );
}

function ModeNote() {
  const { t } = usePreferences();
  const [demo, setDemo] = useState(false);
  useEffect(() => {
    api<{ configured: boolean; consent: boolean }>("/assistant/status")
      .then((s) => setDemo(!s.configured || !s.consent))
      .catch(() => setDemo(false)); // each answer also names its mode
  }, []);
  return demo ? <Note>{t("demoModeText")}</Note> : null;
}

export function Assistant() {
  const { t } = usePreferences();
  return (
    <>
      <PageTitle>{t("assistantTitle")}</PageTitle>
      <p className="-mt-4 mb-4 text-sm text-muted">{t("assistantIntro")}</p>
      <div className="mb-6">
        <ModeNote />
      </div>
      <WithMappedDataset>{(dataset) => <Chat dataset={dataset} />}</WithMappedDataset>
    </>
  );
}
