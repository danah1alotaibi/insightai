import { useState, type FormEvent } from "react";
import { PreferenceButtons } from "@/components/PreferenceButtons";
import { Button } from "@/components/ui/button";
import { Alert, Card, Field, PageTitle } from "@/components/ui/primitives";
import { AiConsentCard } from "@/features/settings/AiConsentCard";
import { ApiKeysCard } from "@/features/settings/ApiKeysCard";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { api, type Session, type User } from "@/lib/api";
import { errorKey } from "@/lib/errors";

type Status = { ok: boolean; key: Key } | null;

/** Submit handling shared by both forms. */
function useSubmit(action: (data: Record<string, FormDataEntryValue>) => Promise<void>) {
  const [status, setStatus] = useState<Status>(null);
  const [busy, setBusy] = useState(false);
  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setStatus(null);
    try {
      await action(Object.fromEntries(new FormData(form)));
      setStatus({ ok: true, key: "saved" });
    } catch (e) {
      setStatus({ ok: false, key: errorKey(e, { 400: "errCurrentPassword" }) });
    } finally {
      setBusy(false);
    }
  }
  return { status, busy, onSubmit };
}

function Message({ status }: { status: Status }) {
  const { t } = usePreferences();
  if (!status) return null;
  if (!status.ok) return <Alert>{t(status.key)}</Alert>;
  return (
    <p role="status" className="text-sm text-primary">
      {t(status.key)}
    </p>
  );
}

export function Settings() {
  const { t } = usePreferences();
  const { user, setUser, startSession } = useAuth();
  const profile = useSubmit(async (data) => setUser(await api<User>("/users/me", "PATCH", data)));
  const [passwordFormKey, setPasswordFormKey] = useState(0);
  const password = useSubmit(async (data) => {
    startSession(await api<Session>("/users/me/password", "POST", data));
    setPasswordFormKey((k) => k + 1); // clears the fields
  });

  return (
    <>
      <PageTitle>{t("settings")}</PageTitle>
      <div className="max-w-md space-y-6">
        <Card>
          <h2 className="mb-4 font-semibold">{t("profile")}</h2>
          <form onSubmit={profile.onSubmit} className="space-y-4">
            <Field label={t("fullName")} name="full_name" defaultValue={user?.full_name} required minLength={2} maxLength={100} />
            <Message status={profile.status} />
            <Button type="submit" disabled={profile.busy}>
              {t("save")}
            </Button>
          </form>
        </Card>
        <Card>
          <h2 className="mb-4 font-semibold">{t("changePassword")}</h2>
          <form key={passwordFormKey} onSubmit={password.onSubmit} className="space-y-4">
            <Field label={t("currentPassword")} name="current_password" type="password" required autoComplete="current-password" dir="ltr" />
            <Field label={t("newPassword")} name="new_password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" hint={t("passwordHint")} dir="ltr" />
            <Message status={password.status} />
            <Button type="submit" disabled={password.busy}>
              {t("changePassword")}
            </Button>
          </form>
        </Card>
        <Card>
          <h2 className="mb-2 font-semibold">{t("appearance")}</h2>
          <PreferenceButtons />
        </Card>
        <AiConsentCard />
        <ApiKeysCard />
      </div>
    </>
  );
}
