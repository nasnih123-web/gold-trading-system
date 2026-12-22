import { createContext, useContext, useMemo, type ReactNode } from "react";
import { usePrefs } from "@/app/prefs";

export type Lang = "fa" | "en";

/** Shared vocabulary. Page-specific copy uses `L(en, fa)` inline so both languages ship together. */
const dict = {
  appName: { en: "Gold Trading System", fa: "سامانه معاملاتی طلا" },
  dashboard: { en: "Dashboard", fa: "داشبورد" },
  markets: { en: "Markets", fa: "بازارها" },
  chart: { en: "Advanced Chart", fa: "نمودار پیشرفته" },
  tradingDesk: { en: "Trading Desk", fa: "میز معاملات" },
  trades: { en: "Trade Management", fa: "مدیریت معاملات" },
  strategies: { en: "Strategies", fa: "استراتژی‌ها" },
  builder: { en: "Strategy Builder", fa: "سازنده استراتژی" },
  backtest: { en: "Backtest Lab", fa: "آزمایشگاه بک‌تست" },
  forward: { en: "Forward Testing", fa: "آزمون فوروارد" },
  data: { en: "Historical Data", fa: "داده‌های تاریخی" },
  ai: { en: "AI Intelligence", fa: "مرکز هوش مصنوعی" },
  accounts: { en: "Accounts & Portfolio", fa: "حساب‌ها و پرتفوی" },
  funds: { en: "Deposits & Withdrawals", fa: "گردش مالی" },
  news: { en: "News & Calendar", fa: "اخبار و تقویم" },
  analytics: { en: "Analytics & Reports", fa: "تحلیل و گزارش" },
  risk: { en: "Risk Management", fa: "مدیریت ریسک" },
  notifications: { en: "Notifications", fa: "اعلان‌ها" },
  health: { en: "System Health", fa: "سلامت سامانه" },
  settings: { en: "Settings", fa: "تنظیمات" },
  groupOverview: { en: "Overview", fa: "نمای کلی" },
  groupTrading: { en: "Trading", fa: "معاملات" },
  groupResearch: { en: "Research", fa: "پژوهش" },
  groupFinance: { en: "Finance", fa: "مالی" },
  groupSystem: { en: "System", fa: "سامانه" },
  demo: { en: "DEMO", fa: "نمایشی" },
  demoData: { en: "Demo data — not real", fa: "داده نمایشی — غیرواقعی" },
  search: { en: "Search…", fa: "جست‌وجو…" },
  phaseNext: { en: "Not available in this version", fa: "در این نسخه در دسترس نیست" },
  tradingLocked: { en: "Live trading locked · paper only", fa: "معاملات واقعی قفل است · فقط کاغذی" },
  emergency: { en: "Emergency", fa: "اضطراری" },
  close: { en: "Close", fa: "بستن" },
  cancel: { en: "Cancel", fa: "انصراف" },
  confirm: { en: "Confirm", fa: "تأیید" },
  noData: { en: "No data yet", fa: "هنوز داده‌ای نیست" },
  connected: { en: "Connected", fa: "متصل" },
  disconnected: { en: "Disconnected", fa: "قطع" },
  notConfigured: { en: "Not configured", fa: "پیکربندی نشده" },
} as const;
export type DictKey = keyof typeof dict;

interface I18n {
  lang: Lang;
  dir: "rtl" | "ltr";
  t: (k: DictKey) => string;
  L: (en: string, fa: string) => string;
  fmtNum: (v: number, digits?: number) => string;
  fmtMoney: (v: number, ccy?: string, digits?: number) => string;
  fmtPct: (v: number, digits?: number) => string;
  fmtDate: (d: Date | string, withTime?: boolean) => string;
}
const Ctx = createContext<I18n | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const { prefs } = usePrefs();
  const lang = prefs.lang;
  const value = useMemo<I18n>(() => {
    // Financial numbers always use Latin digits + LTR for unambiguous reading; dates follow locale.
    const nf = (d: number) => new Intl.NumberFormat("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
    return {
      lang,
      dir: lang === "fa" ? "rtl" : "ltr",
      t: (k) => dict[k][lang],
      L: (en, fa) => (lang === "fa" ? fa : en),
      fmtNum: (v, d = 2) => nf(d).format(v),
      fmtMoney: (v, ccy = "USD", d = 2) => `${v < 0 ? "−" : ""}${ccy === "USD" ? "$" : ""}${nf(d).format(Math.abs(v))}${ccy !== "USD" ? " " + ccy : ""}`,
      fmtPct: (v, d = 2) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf(d).format(Math.abs(v))}%`,
      fmtDate: (d, withTime = true) =>
        new Intl.DateTimeFormat(lang === "fa" ? "fa-IR-u-nu-latn" : "en-GB", {
          year: "numeric", month: "short", day: "2-digit", ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
        }).format(typeof d === "string" ? new Date(d) : d),
    };
  }, [lang]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n(): I18n {
  const v = useContext(Ctx);
  if (!v) throw new Error("useI18n outside provider");
  return v;
}
