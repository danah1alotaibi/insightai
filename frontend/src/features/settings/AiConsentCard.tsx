import { useState } from "react";
import { LoadState } from "@/components/LoadState";
import { Alert, Card } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { api, type User } from "@/lib/api";
import { errorKey } from "@/lib/errors";
import { useLoad } from "@/lib/useLoad";

interface Status {
  configured: boolean;
  provider: string | null;
  model: string | null;
}

export function AiConsentCard() {
  const { t } = usePreferences();
  const { user, setUser } = useAuth();
  const [error, setError] = useState<Key | null>(null);
  const state = useLoad("assistant-status", () => api<Status>("/assistant/status"));

  const change = (llm_consent: boolean) =>
    api<User>("/users/me", "PATCH", { llm_consent })
      .then(setUser)
      .catch((e) => setError(errorKey(e)));

  return (
    <Card>
      <h2 className="mb-2 font-semibold">{t("aiSettings")}</h2>
      <LoadState state={state}>
        {(status) =>
          status.configured ? (
            <div className="space-y-2 text-sm">
              <label className="flex items-start gap-2">
                <input
                  type="checkbox"
                  className="mt-1 size-4 shrink-0 accent-primary"
                  checked={user?.llm_consent ?? false}
                  onChange={(e) => change(e.target.checked)}
                />
                <span>
                  {t("aiConsent")} <bdi className="font-medium">{status.provider}</bdi> (
                  <bdi>{status.model}</bdi>).
                </span>
              </label>
              <p className="text-muted">{t("aiConsentNote")}</p>
              {error && <Alert>{t(error)}</Alert>}
            </div>
          ) : (
            <p className="text-sm text-muted">{t("aiNotConfigured")}</p>
          )
        }
      </LoadState>
    </Card>
  );
}
