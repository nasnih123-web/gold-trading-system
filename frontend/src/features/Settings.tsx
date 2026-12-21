import { useState, type ReactNode } from "react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Card, Field, FutureButton, Notice, PageHeader, Segmented, Switch, inputCls } from "@/design-system/ui";
import { useGlass } from "@/design-system/glass";

const TABS = ["general", "appearance", "language", "desktop", "web", "accounts", "mt5", "data", "ai", "telegram", "risk", "notifications", "security", "privacy", "about"] as const;

function Row({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <div className="flex items-center justify-between gap-4 border-b border-line py-3 last:border-0"><div><div className="text-[13.5px]">{label}</div>{hint && <div className="text-[12px] text-fg-3">{hint}</div>}</div><div className="shrink-0">{children}</div></div>;
}

export default function Settings() {
  const { L, t } = useI18n();
  const { prefs, set } = usePrefs();
  const { engine } = useGlass();
  const [tab, setTab] = useState<(typeof TABS)[number]>("appearance");
  const names: Record<string, string> = { general: L("General", "عمومی"), appearance: L("Appearance", "ظاهر"), language: L("Language", "زبان"), desktop: L("Desktop", "دسکتاپ"), web: L("Web Panel", "پنل وب"), accounts: L("Accounts", "حساب‌ها"), mt5: "MT5", data: L("Market Data", "داده بازار"), ai: L("AI Providers", "ارائه‌دهندگان AI"), telegram: "Telegram", risk: L("Risk", "ریسک"), notifications: L("Notifications", "اعلان‌ها"), security: L("Security", "امنیت"), privacy: L("Privacy", "حریم خصوصی"), about: L("About", "درباره") };
  const future = (what: string) => <><Notice>{L(`${what} configuration arrives in Phase 1. Secrets will be stored in the Windows Credential Manager, never in files or the database.`, `پیکربندی ${what} در فاز یک اضافه می‌شود. اسرار در Windows Credential Manager ذخیره می‌شوند، نه در فایل یا پایگاه داده.`)}</Notice><div className="mt-3"><FutureButton>{L("Configure", "پیکربندی")}</FutureButton></div></>;
  return (
    <div>
      <PageHeader title={t("settings")} demo={false} />
      <div className="grid gap-3 lg:grid-cols-[220px_1fr]">
        <nav aria-label="Settings sections" className="panel flex gap-1 overflow-x-auto p-2 lg:flex-col">
          {TABS.map((k) => <button key={k} type="button" aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)} className={`whitespace-nowrap rounded-[10px] px-3 py-2 text-start text-[13px] ${tab === k ? "bg-[var(--gold-soft)] font-semibold text-gold" : "text-fg-2 hover:bg-surface-2"}`}>{names[k]}</button>)}
        </nav>
        <Card title={names[tab]}>
          {tab === "general" && <><Row label={L("Environment", "محیط")} hint={L("LIVE is disabled in Phase 0", "LIVE در فاز صفر غیرفعال است")}><Segmented label="env" size="sm" value={prefs.env} onChange={(v) => v === "demo" && set("env", v)} options={[{ value: "demo", label: "DEMO" }, { value: "live", label: "LIVE 🔒" }]} /></Row>
            <Row label={L("Onboarding", "راهنمای شروع")}><button className="text-[13px] text-gold hover:underline" onClick={() => set("onboarded", false)}>{L("Run again", "اجرای مجدد")}</button></Row></>}
          {tab === "appearance" && <>
            <Row label={L("Theme", "تم")}><Segmented label="theme" size="sm" value={prefs.theme} onChange={(v) => set("theme", v)} options={[{ value: "dark", label: "Dark Graphite" }, { value: "light", label: "Light Pearl" }]} /></Row>
            <Row label="Liquid Glass" hint={L(`Engine state: ${engine}. Requires WebGPU.`, `وضعیت موتور: ${engine}. نیازمند WebGPU.`)}><Switch label="Liquid Glass" checked={prefs.glass === "auto"} onChange={(v) => set("glass", v ? "auto" : "off")} /></Row>
            <Row label={L("Reduced motion", "کاهش حرکت")} hint={L("System setting is always respected as well", "تنظیم سیستم همیشه رعایت می‌شود")}><Switch label="motion" checked={prefs.motion === "reduced"} onChange={(v) => set("motion", v ? "reduced" : "full")} /></Row>
            <Row label={L("Collapsed sidebar", "منوی جمع‌شده")}><Switch label="sidebar" checked={prefs.sidebarCollapsed} onChange={(v) => set("sidebarCollapsed", v)} /></Row></>}
          {tab === "language" && <Row label={L("Interface language", "زبان رابط")} hint={L("Numbers stay Latin & LTR for financial clarity", "اعداد مالی برای وضوح لاتین و چپ‌به‌راست می‌مانند")}><Segmented label="lang" size="sm" value={prefs.lang} onChange={(v) => set("lang", v)} options={[{ value: "fa", label: "فارسی" }, { value: "en", label: "English" }]} /></Row>}
          {tab === "desktop" && <><Row label={L("Start minimized to tray", "شروع در Tray")}><Badge>Phase 1</Badge></Row><Row label={L("Keep running in background", "اجرا در پس‌زمینه")}><Badge>Phase 1</Badge></Row><Row label={L("Backend supervision", "نظارت بر Backend")} hint="127.0.0.1 only"><Badge tone="pos">on</Badge></Row></>}
          {tab === "web" && <Notice tone="warn">{L("The web panel only reaches a backend that is running. Remote access requires the Cloud Mode backend on a VPS with TLS and authentication — disabled in Phase 0.", "پنل وب فقط به Backend در حال اجرا دسترسی دارد. دسترسی از راه دور نیازمند Backend ابری روی VPS با TLS و احراز هویت است — در فاز صفر غیرفعال.")}</Notice>}
          {tab === "accounts" && future("Accounts")}
          {tab === "mt5" && future("MetaTrader 5")}
          {tab === "data" && <>{future("Market data")}<div className="mt-3"><Field label={L("Stale threshold (seconds)", "آستانه کهنگی (ثانیه)")}>{(id) => <input id={id} className={`${inputCls} num max-w-[160px]`} defaultValue="10" />}</Field></div></>}
          {tab === "ai" && future("OpenRouter / Groq")}
          {tab === "telegram" && future("Telegram bot")}
          {tab === "risk" && <Notice>{L("Risk limits live on the Risk Management page.", "محدودیت‌های ریسک در صفحه مدیریت ریسک قرار دارند.")}</Notice>}
          {tab === "notifications" && ["Signals", "Position updates", "SL / TP", "API failures", "Broker disconnect", "Risk alerts"].map((n) => <Row key={n} label={n}><Switch label={n} checked onChange={() => {}} disabled /></Row>)}
          {tab === "security" && <><Row label={L("Local API token", "توکن API محلی")} hint={L("Generated per launch by the desktop shell", "در هر اجرا توسط پوسته دسکتاپ تولید می‌شود")}><Badge tone="pos">active</Badge></Row><Row label={L("API bind address", "آدرس اتصال API")}><span className="num">127.0.0.1</span></Row><Row label={L("Imported code execution", "اجرای کد وارداتی")}><Badge tone="neg">blocked</Badge></Row></>}
          {tab === "privacy" && <Notice>{L("No telemetry. Nothing leaves this computer in Phase 0 except local loopback calls.", "بدون ارسال داده تحلیلی. در فاز صفر چیزی جز درخواست‌های محلی از این کامپیوتر خارج نمی‌شود.")}</Notice>}
          {tab === "about" && <dl className="grid grid-cols-[160px_1fr] gap-y-2 text-[13px]"><dt className="text-fg-3">Version</dt><dd className="num">0.0.1-phase0</dd><dt className="text-fg-3">UI</dt><dd>React 19 · Vite · Tailwind 4 · ECharts 5</dd><dt className="text-fg-3">Glass</dt><dd>@glass-hq/liquid-glass 0.0.2 (MIT)</dd><dt className="text-fg-3">Fonts</dt><dd>Vazirmatn (OFL-1.1), Inter (OFL-1.1)</dd></dl>}
        </Card>
      </div>
    </div>
  );
}
