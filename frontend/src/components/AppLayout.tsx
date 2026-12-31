import {
  AlertTriangle,
  BarChart3,
  Bot,
  Database,
  FileText,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  TrendingUp,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "@/features/auth/AuthContext";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { cn } from "@/lib/utils";
import { PreferenceButtons } from "./PreferenceButtons";
import { Button } from "./ui/button";
import { Alert } from "./ui/primitives";

export const NAV: { path: string; label: Key; icon: typeof Bot; phase?: number }[] = [
  { path: "overview", label: "overview", icon: LayoutDashboard },
  { path: "datasets", label: "datasets", icon: Database },
  { path: "quality", label: "quality", icon: ShieldCheck, phase: 2 },
  { path: "analytics", label: "analytics", icon: BarChart3, phase: 2 },
  { path: "anomalies", label: "anomalies", icon: AlertTriangle, phase: 3 },
  { path: "forecasting", label: "forecasting", icon: TrendingUp, phase: 3 },
  { path: "assistant", label: "assistant", icon: Bot, phase: 4 },
  { path: "recommendations", label: "recommendations", icon: Lightbulb, phase: 4 },
  { path: "reports", label: "reports", icon: FileText, phase: 5 },
  { path: "settings", label: "settings", icon: Settings },
];

export function AppLayout() {
  const { t } = usePreferences();
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [failed, setFailed] = useState(false);

  return (
    <div className="min-h-screen lg:flex">
      <header className="flex items-center justify-between border-b border-border bg-card p-2 lg:hidden">
        <Button variant="ghost" size="icon" onClick={() => setOpen(true)} aria-label={t("openMenu")}>
          <Menu size={20} />
        </Button>
        <span className="font-semibold">InsightAI</span>
        <span className="size-10" />
      </header>

      <aside
        className={cn(
          "fixed inset-y-0 start-0 z-20 w-64 flex-col overflow-y-auto bg-sidebar p-3 text-sidebar-foreground lg:sticky lg:top-0 lg:flex lg:h-screen",
          open ? "flex" : "hidden",
        )}
      >
        <div className="mb-4 flex items-center justify-between px-3 py-2">
          <span className="text-lg font-semibold text-white">InsightAI</span>
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setOpen(false)}
            aria-label={t("closeMenu")}
          >
            <X size={18} />
          </Button>
        </div>
        <nav className="flex-1 space-y-1">
          {NAV.map(({ path, label, icon: Icon }) => (
            <NavLink
              key={path}
              to={`/app/${path}`}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm hover:bg-white/10",
                  isActive && "bg-white/10 font-medium text-teal-300",
                )
              }
            >
              <Icon size={18} aria-hidden />
              {t(label)}
            </NavLink>
          ))}
        </nav>
        <p className="truncate px-3 pb-2 text-xs">{user?.email}</p>
        <Button
          variant="ghost"
          className="justify-start"
          onClick={() => logout().catch(() => setFailed(true))}
        >
          <LogOut size={18} aria-hidden />
          {t("signOut")}
        </Button>
      </aside>

      <div className="min-w-0 flex-1">
        <div className="flex justify-end px-4 py-2">
          <PreferenceButtons />
        </div>
        <main className="mx-auto max-w-5xl px-4 pb-10">
          {failed && <Alert>{t("errNetwork")}</Alert>}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
