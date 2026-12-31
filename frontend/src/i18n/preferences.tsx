/** Language (with text direction) and light/dark theme. */
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { translations, type Key, type Lang } from "./translations";

type Theme = "light" | "dark";
interface Preferences {
  lang: Lang;
  theme: Theme;
  t: (key: Key) => string;
  toggleLang: () => void;
  toggleTheme: () => void;
}

const Context = createContext<Preferences | null>(null);

// Storage can throw (private mode, blocked site data), so never rely on it.
function load(key: string) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function store(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* preference simply is not remembered */
  }
}

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => (load("lang") === "ar" ? "ar" : "en"));
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = load("theme");
    if (saved === "light" || saved === "dark") return saved;
    return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    store("lang", lang);
  }, [lang]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    store("theme", theme);
  }, [theme]);

  const value: Preferences = {
    lang,
    theme,
    t: (key) => translations[lang][key],
    toggleLang: () => setLang((l) => (l === "en" ? "ar" : "en")),
    toggleTheme: () => setTheme((v) => (v === "light" ? "dark" : "light")),
  };
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function usePreferences() {
  const value = useContext(Context);
  if (!value) throw new Error("usePreferences needs PreferencesProvider");
  return value;
}
