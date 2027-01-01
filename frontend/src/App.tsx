import { Link, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AppLayout } from "@/components/AppLayout";
import { PageTitle } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import { AuthPage } from "@/pages/AuthPage";
import { DatasetProvider } from "@/features/datasets/DatasetContext";
import { Analytics } from "@/pages/Analytics";
import { Anomalies } from "@/pages/Anomalies";
import { Assistant } from "@/pages/Assistant";
import { Datasets } from "@/pages/Datasets";
import { Forecasting } from "@/pages/Forecasting";
import { Landing } from "@/pages/Landing";
import { Overview } from "@/pages/Overview";
import { Quality } from "@/pages/Quality";
import { Recommendations } from "@/pages/Recommendations";
import { Reports } from "@/pages/Reports";
import { Settings } from "@/pages/Settings";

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
        <Route
          path="/app"
          element={
            <DatasetProvider>
              <AppLayout />
            </DatasetProvider>
          }
        >
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<Overview />} />
          <Route path="datasets" element={<Datasets />} />
          <Route path="quality" element={<Quality />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="settings" element={<Settings />} />
          <Route path="anomalies" element={<Anomalies />} />
          <Route path="forecasting" element={<Forecasting />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="recommendations" element={<Recommendations />} />
          <Route path="reports" element={<Reports />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
