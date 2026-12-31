import { Link, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AppLayout, NAV } from "@/components/AppLayout";
import { Card, PageTitle } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import { AuthPage } from "@/pages/AuthPage";
import { Datasets, Overview } from "@/pages/Datasets";
import { Landing } from "@/pages/Landing";
import { Settings } from "@/pages/Settings";
import type { Key } from "@/i18n/translations";

/** A UX guard only. The real protection is the API checking every request. */
function RequireAuth() {
  const { user, loading } = useAuth();
  const { t } = usePreferences();
  if (loading)
    return (
      <p role="status" className="p-8">
        {t("loading")}
      </p>
    );
  return user ? <Outlet /> : <Navigate to="/login" replace />;
}

function Planned({ title, phase }: { title: Key; phase: number }) {
  const { t, lang } = usePreferences();
  return (
    <>
      <PageTitle>{t(title)}</PageTitle>
      <Card>
        <h2 className="font-semibold">{t("planned")}</h2>
        <p className="mt-1 text-sm text-muted">
          {t("plannedText")} {phase.toLocaleString(lang)}.
        </p>
      </Card>
    </>
  );
}

function NotFound() {
  const { t } = usePreferences();
  return (
    <div className="p-8">
      <PageTitle>{t("notFound")}</PageTitle>
      <Link className="text-primary underline" to="/">
        {t("home")}
      </Link>
    </div>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<AuthPage key="login" mode="login" />} />
      <Route path="/register" element={<AuthPage key="register" mode="register" />} />
      <Route element={<RequireAuth />}>
        <Route path="/app" element={<AppLayout />}>
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<Overview />} />
          <Route path="datasets" element={<Datasets />} />
          <Route path="settings" element={<Settings />} />
          {NAV.filter((n) => n.phase).map((n) => (
            <Route key={n.path} path={n.path} element={<Planned title={n.label} phase={n.phase!} />} />
          ))}
        </Route>
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
