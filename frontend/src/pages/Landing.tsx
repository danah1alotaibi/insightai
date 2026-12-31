import { Link } from "react-router-dom";
import { PreferenceButtons } from "@/components/PreferenceButtons";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";

export function Landing() {
  const { t } = usePreferences();
  const { user } = useAuth();
  return (
    <div className="mx-auto flex min-h-screen max-w-5xl flex-col px-4">
      <header className="flex items-center justify-between py-4">
        <span className="text-lg font-semibold">InsightAI</span>
        <PreferenceButtons />
      </header>
      <main className="flex flex-1 flex-col justify-center pb-24">
        <p className="mb-3 text-sm font-medium text-primary">{t("tagline")}</p>
        <h1 className="max-w-2xl text-3xl font-semibold leading-tight sm:text-5xl">
          {t("heroTitle")}
        </h1>
        <p className="mt-5 max-w-xl text-muted">{t("heroText")}</p>
        <div className="mt-8 flex flex-wrap gap-3">
          {user ? (
            <Button asChild>
              <Link to="/app/overview">{t("overview")}</Link>
            </Button>
          ) : (
            <>
              <Button asChild>
                <Link to="/register">{t("createAccount")}</Link>
              </Button>
              <Button asChild variant="outline">
                <Link to="/login">{t("signIn")}</Link>
              </Button>
            </>
          )}
        </div>
        <p className="mt-10 text-sm text-muted">{t("earlyBuild")}</p>
      </main>
    </div>
  );
}
