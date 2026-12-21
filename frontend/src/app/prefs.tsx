import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

export interface Prefs {
  lang: "fa" | "en";
  theme: "dark" | "light";
  sidebarCollapsed: boolean;
  glass: "auto" | "off";
  motion: "full" | "reduced";
  onboarded: boolean;
  accountId: string;
  env: "demo" | "live";
}
const DEFAULTS: Prefs = { lang: "fa", theme: "dark", sidebarCollapsed: false, glass: "auto", motion: "full",
  onboarded: false, accountId: "acc-demo-1", env: "demo" };
const KEY = "gts.prefs.v1";

function load(): Prefs {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : DEFAULTS;
  } catch {
    return DEFAULTS;
  }
}

const Ctx = createContext<{ prefs: Prefs; set: <K extends keyof Prefs>(k: K, v: Prefs[K]) => void } | null>(null);

export function PrefsProvider({ children, initial }: { children: ReactNode; initial?: Partial<Prefs> }) {
  const [prefs, setPrefs] = useState<Prefs>(() => ({ ...load(), ...initial }));
  const set = useCallback(<K extends keyof Prefs>(k: K, v: Prefs[K]) => setPrefs((p) => ({ ...p, [k]: v })), []);
  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(prefs));
    const h = document.documentElement;
    h.lang = prefs.lang;
    h.dir = prefs.lang === "fa" ? "rtl" : "ltr";
    h.dataset.theme = prefs.theme;
    h.dataset.motion = prefs.motion;
  }, [prefs]);
  return <Ctx.Provider value={{ prefs, set }}>{children}</Ctx.Provider>;
}

export function usePrefs() {
  const v = useContext(Ctx);
  if (!v) throw new Error("usePrefs outside provider");
  return v;
}
