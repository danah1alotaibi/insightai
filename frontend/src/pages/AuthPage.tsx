import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { PreferenceButtons } from "@/components/PreferenceButtons";
import { Button } from "@/components/ui/button";
import { Alert, Card, Field } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { api, type Session } from "@/lib/api";
import { errorKey } from "@/lib/errors";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { t } = usePreferences();
  const { user, startSession } = useAuth();
  const [error, setError] = useState<Key | null>(null);
  const [busy, setBusy] = useState(false);
  const isRegister = mode === "register";

  if (user) return <Navigate to="/app/overview" replace />;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = Object.fromEntries(new FormData(event.currentTarget));
      startSession(await api<Session>(`/auth/${mode}`, "POST", body));
    } catch (e) {
      setError(errorKey(e, { 401: "errCredentials", 409: "errEmailTaken" }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-4">
      <Link to="/" className="text-lg font-semibold">
        InsightAI
      </Link>
      <Card className="w-full max-w-sm">
        <h1 className="mb-5 text-xl font-semibold">{t(isRegister ? "createAccount" : "signIn")}</h1>
        <form onSubmit={submit} className="space-y-4">
          {error && <Alert>{t(error)}</Alert>}
          {isRegister && (
            <Field label={t("fullName")} name="full_name" required minLength={2} maxLength={100} autoComplete="name" />
          )}
          <Field label={t("email")} name="email" type="email" required autoComplete="email" dir="ltr" />
          <Field
            label={t("password")}
            name="password"
            type="password"
            required
            minLength={isRegister ? 8 : 1}
            maxLength={128}
            autoComplete={isRegister ? "new-password" : "current-password"}
            hint={isRegister ? t("passwordHint") : undefined}
            dir="ltr"
          />
          <Button type="submit" className="w-full" disabled={busy}>
            {busy ? t("loading") : t(isRegister ? "createAccount" : "signIn")}
          </Button>
        </form>
        <p className="mt-4 text-sm text-muted">
          {t(isRegister ? "haveAccount" : "noAccount")}{" "}
          <Link className="text-primary underline" to={isRegister ? "/login" : "/register"}>
            {t(isRegister ? "signIn" : "createAccount")}
          </Link>
        </p>
      </Card>
      <PreferenceButtons />
    </div>
  );
}
