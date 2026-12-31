import { Moon, Sun } from "lucide-react";
import { usePreferences } from "@/i18n/preferences";
import { Button } from "./ui/button";

export function PreferenceButtons() {
  const { t, theme, toggleLang, toggleTheme } = usePreferences();
  return (
    <div className="flex items-center gap-1">
      <Button variant="ghost" onClick={toggleLang}>
        {t("switchLanguage")}
      </Button>
      <Button
        variant="ghost"
        size="icon"
        onClick={toggleTheme}
        aria-label={t(theme === "dark" ? "lightMode" : "darkMode")}
      >
        {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
      </Button>
    </div>
  );
}
