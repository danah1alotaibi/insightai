import type { ReactNode } from "react";
import { usePreferences } from "@/i18n/preferences";
import type { useLoad } from "@/lib/useLoad";
import { Button } from "./ui/button";
import { Alert } from "./ui/primitives";

/** Loading and error states for one useLoad() result, then the content. */
export function LoadState<T>({
  state,
  children,
}: {
  state: ReturnType<typeof useLoad<T>>;
  children: (data: T) => ReactNode;
}) {
  const { t } = usePreferences();
  if (state.error)
    return (
      <div className="space-y-3">
        <Alert>{t(state.error)}</Alert>
        <Button variant="outline" onClick={state.reload}>
          {t("retry")}
        </Button>
      </div>
    );
  if (!state.data) return <p role="status">{t("loading")}</p>;
  return (
    <div className={state.busy ? "opacity-50 transition-opacity" : "transition-opacity"} aria-busy={state.busy}>
      {children(state.data)}
    </div>
  );
}
