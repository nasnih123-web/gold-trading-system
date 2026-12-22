import { useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Button, Card, Field, Notice, PageHeader, Segmented, Switch, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useGlass } from "@/design-system/glass";
import { useApi } from "@/hooks/useApi";
import { useBackend } from "@/hooks/useBackend";
import { apiDelete, apiPost, apiPut, type ConnectorRow, type LiveStatus } from "@/services/api";
import { Mt5HealthPanel, type Mt5Health } from "./Mt5Health";
import { LiveGateSection } from "./LiveGate";
import { SessionsSection } from "./SecuritySessions";

const TABS = ["general", "appearance", "language", "desktop", "web", "accounts", "mt5", "data", "ai", "telegram", "risk", "notifications", "security", "privacy", "about"] as const;
interface AllSettings { mt5: { enabled: boolean; login: string | null; server: string | null; terminal_path: string | null; symbol_map?: Record<string, string>; symbol_suffix?: string | null; stale_after_seconds?: number } | null; telegram: { enabled: boolean; chat_id: string | null; categories: string[] } | null;
  ai: { order: string[]; models: Record<string, string>; timeout_s: number; monthly_request_limit: number | null } | null; live_trading_enabled: boolean | null; secrets: Record<string, boolean> }
interface UserRow { id: string; email: string; display_name: string; role: string; is_active: boolean; has_password: boolean }

function Row({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line py-3 last:border-0"><div className="min-w-0"><div className="text-[13.5px]">{label}</div>{hint && <div className="text-[12px] text-fg-3">{hint}</div>}</div><div className="shrink-0">{children}</div></div>;
}

function SecretRow({ name, label, configured, onDone }: { name: string; label: string; configured: boolean; onDone: () => void }) {
  const { L } = useI18n();
  const [v, setV] = useState("");
  const save = async () => { try { await apiPut(`/settings/secrets/${name}`, { value: v }); setV(""); onDone(); toast({ kind: "success", title: L("Saved to the OS keychain", "در Keychain سیستم‌عامل ذخیره شد") }); } catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); } };
  const del = async () => { await apiDelete(`/settings/secrets/${name}`).catch(() => undefined); onDone(); };
  return <Row label={label} hint={configured ? L("Configured (value is never shown)", "پیکربندی شده (مقدار هرگز نمایش داده نمی‌شود)") : L("Not configured", "پیکربندی نشده")}>
    <div className="flex items-center gap-2"><input type="password" autoComplete="off" aria-label={label} className={`${inputCls} w-[220px]`} value={v} onChange={(e) => setV(e.target.value)} placeholder="••••••" />
      <Button size="sm" variant="primary" disabledReason={v.length < 4 ? L("Enter the value", "مقدار را وارد کنید") : undefined} onClick={save}>{L("Save", "ذخیره")}</Button>
      {configured && <Button size="sm" variant="ghost" onClick={del}>{L("Remove", "حذف")}</Button>}</div></Row>;
}

export default function Settings() {
  const { L, t } = useI18n();
  const nav = useNavigate();
  const { prefs, set } = usePrefs();
  const { engine } = useGlass();
  const be = useBackend();
  const on = be.status === "up";
  const all = useApi<AllSettings>(on ? "/settings" : null);
  const conns = useApi<ConnectorRow[]>(on ? "/settings/connectors" : null);
  const live = useApi<{ live: LiveStatus }>(on ? "/execution/status" : null);
  const authSt = useApi<{ mode: string }>(on ? "/auth/status" : null);
  const users = useApi<UserRow[]>(on ? "/auth/users" : null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("appearance");
  const [mt5, setMt5] = useState({ enabled: false, login: "", server: "", terminal_path: "", symbol_map: "", symbol_suffix: "", stale_after_seconds: "30" });
  const mt5h = useApi<Mt5Health>(on && tab === "mt5" ? "/settings/mt5/health" : null);
  const [tg, setTg] = useState({ enabled: false, chat_id: "", categories: ["SIGNAL", "POSITION", "RISK", "EMERGENCY", "SYSTEM"] as string[] });
  const [ai, setAi] = useState({ order: "openrouter,groq", openrouter: "", groq: "", limit: "" });
  const [phrase, setPhrase] = useState("");
  const [nu, setNu] = useState({ email: "", display_name: "", password: "", role: "viewer" });
  useEffect(() => {
    const d = all.data; if (!d) return;
    if (d.mt5) setMt5({ enabled: d.mt5.enabled, login: d.mt5.login ?? "", server: d.mt5.server ?? "", terminal_path: d.mt5.terminal_path ?? "",
      symbol_map: Object.entries(d.mt5.symbol_map ?? {}).map(([k, v]) => `${k}=${v}`).join(", "), symbol_suffix: d.mt5.symbol_suffix ?? "", stale_after_seconds: String(d.mt5.stale_after_seconds ?? 30) });
    if (d.telegram) setTg({ enabled: d.telegram.enabled, chat_id: d.telegram.chat_id ?? "", categories: d.telegram.categories });
    if (d.ai) setAi({ order: d.ai.order.join(","), openrouter: d.ai.models.openrouter ?? "", groq: d.ai.models.groq ?? "", limit: d.ai.monthly_request_limit ? String(d.ai.monthly_request_limit) : "" });
  }, [all.data]);
  const sec = all.data?.secrets ?? {};
  const reload = () => { all.reload(); conns.reload(); live.reload(); users.reload(); };
  const put = async (path: string, body: unknown, ok: string) => { try { await apiPut(path, body); toast({ kind: "success", title: ok }); reload(); } catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); } };
  const names: Record<string, string> = { general: L("General", "عمومی"), appearance: L("Appearance", "ظاهر"), language: L("Language", "زبان"), desktop: L("Desktop", "دسکتاپ"), web: L("Web Panel", "پنل وب"), accounts: L("Accounts", "حساب‌ها"), mt5: "MT5", data: L("Market Data", "داده بازار"), ai: L("AI Providers", "ارائه‌دهندگان AI"), telegram: "Telegram", risk: L("Risk", "ریسک"), notifications: L("Notifications", "اعلان‌ها"), security: L("Security", "امنیت"), privacy: L("Privacy", "حریم خصوصی"), about: L("About", "درباره") };
  const conn = (k: string) => conns.data?.find((c) => c.kind === k || c.name === k);
  const offline = !on ? <Notice tone="warn">{L("Backend offline: these settings are stored by the local backend.", "Backend آفلاین است: این تنظیمات توسط Backend محلی ذخیره می‌شوند.")}</Notice> : null;
  return (
    <div>
      <PageHeader title={t("settings")} demo={false} />
      <div className="grid gap-3 lg:grid-cols-[220px_1fr]">
        <nav aria-label="Settings sections" className="panel flex gap-1 overflow-x-auto p-2 lg:flex-col">
          {TABS.map((k) => <button key={k} type="button" aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)} className={`whitespace-nowrap rounded-[10px] px-3 py-2 text-start text-[13px] ${tab === k ? "bg-[var(--gold-soft)] font-semibold text-gold" : "text-fg-2 hover:bg-surface-2"}`}>{names[k]}</button>)}
        </nav>
        <Card title={names[tab]}>
          {tab === "general" && <><Row label={L("Trading mode", "حالت معامله")} hint={L("Paper trading runs; live trading is OFF (see Security)", "معامله کاغذی فعال است؛ معامله واقعی خاموش است (امنیت را ببینید)")}><Badge tone="warn">PAPER · LIVE OFF</Badge></Row>
            <Row label={L("Onboarding", "راهنمای شروع")}><button className="text-[13px] text-gold hover:underline" onClick={() => set("onboarded", false)}>{L("Run again", "اجرای مجدد")}</button></Row></>}
          {tab === "appearance" && <>
            <Row label={L("Theme", "تم")}><Segmented label="theme" size="sm" value={prefs.theme} onChange={(v) => set("theme", v)} options={[{ value: "dark", label: "Dark Graphite" }, { value: "light", label: "Light Pearl" }]} /></Row>
            <Row label="Liquid Glass" hint={L(`Engine state: ${engine}. Requires WebGPU.`, `وضعیت موتور: ${engine}. نیازمند WebGPU.`)}><Switch label="Liquid Glass" checked={prefs.glass === "auto"} onChange={(v) => set("glass", v ? "auto" : "off")} /></Row>
            <Row label={L("Reduced motion", "کاهش حرکت")} hint={L("System setting is always respected as well", "تنظیم سیستم همیشه رعایت می‌شود")}><Switch label="motion" checked={prefs.motion === "reduced"} onChange={(v) => set("motion", v ? "reduced" : "full")} /></Row>
            <Row label={L("Collapsed sidebar", "منوی جمع‌شده")}><Switch label="sidebar" checked={prefs.sidebarCollapsed} onChange={(v) => set("sidebarCollapsed", v)} /></Row></>}
          {tab === "language" && <Row label={L("Interface language", "زبان رابط")} hint={L("Numbers stay Latin & LTR for financial clarity", "اعداد مالی برای وضوح لاتین و چپ‌به‌راست می‌مانند")}><Segmented label="lang" size="sm" value={prefs.lang} onChange={(v) => set("lang", v)} options={[{ value: "fa", label: "فارسی" }, { value: "en", label: "English" }]} /></Row>}
          {tab === "desktop" && <><Row label={L("Backend sidecar", "Backend همراه")} hint={L("Bundled, loopback only, new token every launch, stops with the app", "همراه برنامه، فقط loopback، توکن جدید در هر اجرا، با برنامه متوقف می‌شود")}><Badge tone={on ? "pos" : "neg"}>{be.status}</Badge></Row>
            <Row label={L("Database", "پایگاه داده")} hint={L("SQLite in %APPDATA%\\dev.goldtradingsystem.desktop (PostgreSQL via GTS_DATABASE_URL)", "SQLite در %APPDATA%\\dev.goldtradingsystem.desktop (PostgreSQL با GTS_DATABASE_URL)")}><Badge>{be.health?.components.find((c) => c.name === "database")?.status ?? "—"}</Badge></Row>
            <Row label={L("Tray", "Tray")} hint={L("Show / Quit from the system tray; Quit stops the backend", "نمایش/خروج از Tray؛ خروج Backend را متوقف می‌کند")}><Badge tone="pos">on</Badge></Row></>}
          {tab === "web" && <><Notice>{L("Web panel mode: run the backend with `python gts_server.py --web` (local accounts, login required, same UI). It binds to 127.0.0.1; exposing it to the Internet needs a VPS with TLS - not configured by this build.", "حالت پنل وب: Backend را با `python gts_server.py --web` اجرا کنید (حساب‌های محلی، ورود لازم، همین رابط). روی 127.0.0.1 گوش می‌دهد؛ دسترسی اینترنتی نیازمند VPS با TLS است - در این نسخه پیکربندی نشده.")}</Notice>
            <div className="mt-2"><Row label={L("Current auth mode", "حالت احراز هویت فعلی")}><Badge>{authSt.data?.mode ?? "—"}</Badge></Row></div></>}
          {tab === "accounts" && <Row label={L("Trading accounts", "حساب‌های معاملاتی")} hint={L("Paper, manual and broker account records", "رکوردهای حساب کاغذی، دستی و بروکر")}><Button size="sm" onClick={() => nav("/accounts")}>{L("Open Accounts", "باز کردن حساب‌ها")}</Button></Row>}
          {tab === "mt5" && <>{offline}
            <Notice tone="warn">{L("Read-only connector (account, positions, symbol specifications). It never sends orders. Requires Windows, the MetaTrader 5 terminal and the official MetaTrader5 Python package; the packaged app does not include that package.", "اتصال فقط‌خواندنی (حساب، موقعیت‌ها، مشخصات نماد). هرگز سفارش ارسال نمی‌کند. نیازمند ویندوز، ترمینال متاتریدر ۵ و پکیج رسمی MetaTrader5 پایتون است؛ نسخه بسته‌بندی‌شده این پکیج را ندارد.")}</Notice>
            <Row label={L("Status", "وضعیت")}><Badge tone={conn("broker")?.status === "CONNECTED" ? "pos" : "neutral"}>{conn("broker")?.status ?? "—"}</Badge></Row>
            <Row label={L("Enabled", "فعال")}><Switch label="mt5" checked={mt5.enabled} onChange={(v) => setMt5({ ...mt5, enabled: v })} /></Row>
            <div className="grid gap-3 py-3 sm:grid-cols-3">
              <Field label="Login">{(id) => <input id={id} dir="ltr" className={inputCls} value={mt5.login} onChange={(e) => setMt5({ ...mt5, login: e.target.value.replace(/\D/g, "") })} />}</Field>
              <Field label="Server">{(id) => <input id={id} dir="ltr" className={inputCls} value={mt5.server} onChange={(e) => setMt5({ ...mt5, server: e.target.value })} />}</Field>
              <Field label={L("Terminal path (optional)", "مسیر ترمینال (اختیاری)")}>{(id) => <input id={id} dir="ltr" className={inputCls} value={mt5.terminal_path} onChange={(e) => setMt5({ ...mt5, terminal_path: e.target.value })} />}</Field>
            </div>
            <div className="grid gap-3 pb-3 sm:grid-cols-3">
              <Field label={L("Symbol mapping (GTS=broker, comma separated)", "نگاشت نماد (GTS=بروکر، با کاما)")}>{(id) => <input id={id} dir="ltr" className={inputCls} placeholder="XAUUSD=XAUUSD.m" value={mt5.symbol_map} onChange={(e) => setMt5({ ...mt5, symbol_map: e.target.value })} />}</Field>
              <Field label={L("Symbol suffix (optional)", "پسوند نماد (اختیاری)")}>{(id) => <input id={id} dir="ltr" className={inputCls} placeholder=".m" value={mt5.symbol_suffix} onChange={(e) => setMt5({ ...mt5, symbol_suffix: e.target.value })} />}</Field>
              <Field label={L("Re-validate after (s)", "اعتبارسنجی مجدد پس از (ثانیه)")}>{(id) => <input id={id} dir="ltr" className={inputCls} value={mt5.stale_after_seconds} onChange={(e) => setMt5({ ...mt5, stale_after_seconds: e.target.value.replace(/\D/g, "") })} />}</Field>
            </div>
            <Button variant="primary" disabledReason={!on ? "offline" : undefined} onClick={() => put("/settings/mt5", { enabled: mt5.enabled, login: mt5.login || null, server: mt5.server || null, terminal_path: mt5.terminal_path || null,
              symbol_map: Object.fromEntries(mt5.symbol_map.split(",").map((x) => x.split("=").map((y) => y.trim())).filter((p) => p.length === 2 && p[0] && p[1])),
              symbol_suffix: mt5.symbol_suffix || null, stale_after_seconds: Number(mt5.stale_after_seconds) || 30 }, L("MT5 settings saved", "تنظیمات MT5 ذخیره شد"))}>{L("Save MT5 settings", "ذخیره تنظیمات MT5")}</Button>
            <Mt5HealthPanel h={mt5h.data} onRefresh={mt5h.reload} />
            <SecretRow name="mt5_password" label={L("MT5 password (keychain)", "رمز MT5 (Keychain)")} configured={!!sec.mt5_password} onDone={reload} /></>}
          {tab === "data" && <>{offline}
            <Row label={L("Iranian market data provider", "منبع داده بازار ایران")} hint={conn("iran_market_data")?.detail ?? undefined}><Badge>{conn("iran_market_data")?.status ?? "—"}</Badge></Row>
            <Row label={L("Manual quotes", "قیمت‌های دستی")} hint={L("Enter dealer/site quotes with their source on the Markets page", "قیمت صراف/سایت را با منبع در صفحه بازارها وارد کنید")}><Button size="sm" onClick={() => nav("/markets")}>{t("markets")}</Button></Row>
            <Row label={L("Historical data", "داده تاریخی")} hint={L("Import broker CSV exports (with server time zone)", "واردکردن CSV بروکر (با منطقه زمانی سرور)")}><Button size="sm" onClick={() => nav("/data")}>{t("data")}</Button></Row>
            <SecretRow name="iran_provider_api_key" label={L("Iranian provider API key (for a future adapter)", "کلید API منبع ایرانی (برای رابط آینده)")} configured={!!sec.iran_provider_api_key} onDone={reload} /></>}
          {tab === "ai" && <>{offline}
            <SecretRow name="openrouter_api_key" label="OpenRouter API key" configured={!!sec.openrouter_api_key} onDone={reload} />
            <SecretRow name="groq_api_key" label="Groq API key" configured={!!sec.groq_api_key} onDone={reload} />
            <div className="grid gap-3 py-3 sm:grid-cols-2">
              <Field label={L("Fallback order", "ترتیب جایگزین")} hint="openrouter,groq">{(id) => <input id={id} dir="ltr" className={inputCls} value={ai.order} onChange={(e) => setAi({ ...ai, order: e.target.value })} />}</Field>
              <Field label={L("Monthly request limit (optional)", "سقف درخواست ماهانه (اختیاری)")}>{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} value={ai.limit} onChange={(e) => setAi({ ...ai, limit: e.target.value.replace(/\D/g, "") })} />}</Field>
              <Field label="OpenRouter model">{(id) => <input id={id} dir="ltr" className={inputCls} placeholder="meta-llama/llama-3.3-70b-instruct:free" value={ai.openrouter} onChange={(e) => setAi({ ...ai, openrouter: e.target.value })} />}</Field>
              <Field label="Groq model">{(id) => <input id={id} dir="ltr" className={inputCls} placeholder="llama-3.3-70b-versatile" value={ai.groq} onChange={(e) => setAi({ ...ai, groq: e.target.value })} />}</Field>
            </div>
            <Button variant="primary" disabledReason={!on ? "offline" : undefined} onClick={() => put("/settings/ai", { order: ai.order.split(",").map((x) => x.trim()).filter((x) => x === "openrouter" || x === "groq"), models: { ...(ai.openrouter ? { openrouter: ai.openrouter } : {}), ...(ai.groq ? { groq: ai.groq } : {}) }, monthly_request_limit: ai.limit ? Number(ai.limit) : null }, L("AI settings saved", "تنظیمات AI ذخیره شد"))}>{L("Save AI settings", "ذخیره تنظیمات AI")}</Button>
            <p className="mt-2 text-[11.5px] text-fg-3">{L("Free models change over time; pick one listed by the provider. Keys live in the Windows Credential Manager, never in files or the database.", "مدل‌های رایگان تغییر می‌کنند؛ یکی از فهرست ارائه‌دهنده انتخاب کنید. کلیدها در Windows Credential Manager هستند، نه در فایل یا پایگاه داده.")}</p></>}
          {tab === "telegram" && <>{offline}
            <SecretRow name="telegram_bot_token" label={L("Bot token (from @BotFather)", "توکن ربات (از ‎@BotFather)")} configured={!!sec.telegram_bot_token} onDone={reload} />
            <Row label={L("Enabled", "فعال")}><Switch label="telegram" checked={tg.enabled} onChange={(v) => setTg({ ...tg, enabled: v })} /></Row>
            <div className="py-3"><Field label="Chat ID">{(id) => <input id={id} dir="ltr" className={`${inputCls} max-w-[260px]`} value={tg.chat_id} onChange={(e) => setTg({ ...tg, chat_id: e.target.value })} />}</Field></div>
            <div className="flex flex-wrap gap-2"><Button variant="primary" disabledReason={!on ? "offline" : undefined} onClick={() => put("/settings/telegram", { ...tg, chat_id: tg.chat_id || null }, L("Telegram settings saved", "تنظیمات تلگرام ذخیره شد"))}>{L("Save", "ذخیره")}</Button>
              <Button onClick={async () => { try { await apiPost("/settings/telegram/test", {}); toast({ kind: "success", title: L("Test message sent", "پیام آزمایشی ارسال شد") }); } catch (e) { toast({ kind: "warn", title: L("Not sent", "ارسال نشد"), body: (e as Error).message }); } }}>{L("Send test message", "ارسال پیام آزمایشی")}</Button></div>
            <p className="mt-2 text-[11.5px] text-fg-3">{L("Outbound alerts only. Commands from Telegram (e.g. emergency stop) are not accepted in this build.", "فقط هشدارهای خروجی. فرمان از تلگرام (مثلاً توقف اضطراری) در این نسخه پذیرفته نمی‌شود.")}</p></>}
          {tab === "risk" && <Row label={L("Risk limits", "محدودیت‌های ریسک")}><Button size="sm" onClick={() => nav("/risk")}>{t("risk")}</Button></Row>}
          {tab === "notifications" && <>{["SIGNAL", "POSITION", "RISK", "EMERGENCY", "SYSTEM", "API"].map((n) => <Row key={n} label={n} hint={L("Push to Telegram", "ارسال به تلگرام")}><Switch label={n} checked={tg.categories.includes(n)} onChange={(v) => setTg({ ...tg, categories: v ? [...tg.categories, n] : tg.categories.filter((x) => x !== n) })} /></Row>)}
            <Button variant="primary" disabledReason={!on ? "offline" : undefined} onClick={() => put("/settings/telegram", { ...tg, chat_id: tg.chat_id || null }, L("Saved", "ذخیره شد"))}>{L("Save", "ذخیره")}</Button>
            <p className="mt-2 text-[11.5px] text-fg-3">{L("All notifications are always kept in the in-app Notifications center.", "همه اعلان‌ها همیشه در مرکز اعلان‌های برنامه نگه داشته می‌شوند.")}</p></>}
          {tab === "security" && <>{offline}
            <Row label={L("Live trading", "معاملات واقعی")} hint={L("OFF by default. Needs confirmed risk limits and a connected broker - and this build has no live order adapter, so orders stay paper-only even when on.", "به‌طور پیش‌فرض خاموش. نیازمند محدودیت ریسک تأییدشده و بروکر متصل است - و این نسخه رابط سفارش واقعی ندارد؛ پس حتی در حالت روشن سفارش‌ها فقط کاغذی‌اند.")}>
              <Badge tone={live.data?.live.live_requested ? "warn" : "pos"}>{live.data?.live.live_requested ? L("requested · still locked", "درخواست‌شده · همچنان قفل") : "OFF"}</Badge></Row>
            <ul className="mb-2 list-disc ps-5 text-[12px] text-fg-3" dir="ltr">{(live.data?.live.reasons ?? []).map((r) => <li key={r} className="text-start">{r}</li>)}</ul>
            <div className="flex flex-wrap items-end gap-2 pb-3">
              <Field label={L('Type "ENABLE LIVE TRADING" to switch on', 'برای روشن کردن «ENABLE LIVE TRADING» را تایپ کنید')}>{(id) => <input id={id} dir="ltr" className={`${inputCls} w-[260px]`} value={phrase} onChange={(e) => setPhrase(e.target.value)} />}</Field>
              <Button variant="danger" disabledReason={phrase !== "ENABLE LIVE TRADING" ? L("Type the phrase exactly", "عبارت را دقیق تایپ کنید") : undefined} onClick={() => put("/settings/live-trading", { enabled: true, phrase }, L("Live trading requested (still locked in this build)", "معامله واقعی درخواست شد (در این نسخه همچنان قفل)"))}>{L("Request live", "درخواست واقعی")}</Button>
              <Button onClick={() => put("/settings/live-trading", { enabled: false }, L("Live trading OFF", "معامله واقعی خاموش شد"))}>{L("Turn OFF", "خاموش")}</Button>
            </div>
            <LiveGateSection on={on && tab === "security"} />
            <SessionsSection on={on && tab === "security"} mode={authSt.data?.mode ?? "token"} />
            <Row label={L("Local API token", "توکن API محلی")} hint={L("Generated per launch by the desktop shell", "در هر اجرا توسط پوسته دسکتاپ تولید می‌شود")}><Badge tone="pos">active</Badge></Row>
            <Row label={L("API bind address", "آدرس اتصال API")}><span className="num">127.0.0.1</span></Row>
            <Row label={L("Imported code execution", "اجرای کد وارداتی")}><Badge tone="neg">blocked</Badge></Row>
            <div className="mt-3 text-[13px] font-semibold">{L("Web panel users (local accounts)", "کاربران پنل وب (حساب‌های محلی)")}</div>
            <ul className="mt-1 grid gap-1 text-[12.5px]">{(users.data ?? []).map((u) => <li key={u.id} className="flex justify-between rounded-lg bg-surface-2 px-3 py-1.5"><span>{u.email}</span><span className="flex flex-wrap items-center gap-1"><Badge>{u.role}</Badge> {u.has_password ? "" : <Badge tone="warn">{L("no password", "بدون رمز")}</Badge>}{!u.is_active && <Badge tone="neg">{L("disabled", "غیرفعال")}</Badge>}
              {u.role !== "owner" && <Button size="sm" variant="ghost" onClick={async () => { try { await apiPut(`/auth/users/${u.id}`, { is_active: !u.is_active }); users.reload(); toast({ kind: "success", title: u.is_active ? L("User disabled; sessions revoked", "کاربر غیرفعال و نشست‌ها لغو شد") : L("User enabled", "کاربر فعال شد") }); } catch (e) { toast({ kind: "warn", title: L("Refused", "رد شد"), body: (e as Error).message }); } }}>{u.is_active ? L("Disable", "غیرفعال") : L("Enable", "فعال")}</Button>}
              <Button size="sm" variant="ghost" onClick={async () => { try { const r = await apiPost<{ revoked: number }>(`/auth/users/${u.id}/revoke-sessions`, {}); toast({ kind: "success", title: L(`${r.revoked} session(s) revoked`, `${r.revoked} نشست لغو شد`) }); } catch (e) { toast({ kind: "warn", title: L("Refused", "رد شد"), body: (e as Error).message }); } }}>{L("Revoke sessions", "لغو نشست‌ها")}</Button></span></li>)}</ul>
            <div className="mt-2 grid gap-2 sm:grid-cols-4">
              <input aria-label="email" placeholder="email" dir="ltr" className={inputCls} value={nu.email} onChange={(e) => setNu({ ...nu, email: e.target.value })} />
              <input aria-label="name" placeholder={L("name", "نام")} className={inputCls} value={nu.display_name} onChange={(e) => setNu({ ...nu, display_name: e.target.value })} />
              <input aria-label="password" type="password" placeholder={L("password (10+)", "رمز (۱۰+)")} className={inputCls} value={nu.password} onChange={(e) => setNu({ ...nu, password: e.target.value })} />
              <select aria-label="role" className={inputCls} value={nu.role} onChange={(e) => setNu({ ...nu, role: e.target.value })}><option value="viewer">viewer</option><option value="admin">admin</option></select>
            </div>
            <div className="mt-2"><Button size="sm" disabledReason={!nu.email || nu.password.length < 10 || !nu.display_name ? L("Email, name and a 10+ character password", "ایمیل، نام و رمز ۱۰+ کاراکتری") : undefined} onClick={async () => { try { await apiPost("/auth/users", nu); setNu({ email: "", display_name: "", password: "", role: "viewer" }); users.reload(); toast({ kind: "success", title: L("User created", "کاربر ایجاد شد") }); } catch (e) { toast({ kind: "warn", title: L("Not created", "ایجاد نشد"), body: (e as Error).message }); } }}>{L("Add user", "افزودن کاربر")}</Button></div></>}
          {tab === "privacy" && <Notice>{L("No telemetry. Outbound connections happen only to services you configure (AI provider, Telegram, MT5 terminal). Secrets stay in the OS keychain.", "بدون ارسال داده تحلیلی. اتصال خروجی فقط به سرویس‌هایی که پیکربندی می‌کنید (ارائه‌دهنده AI، تلگرام، ترمینال MT5) برقرار می‌شود. اسرار در Keychain سیستم‌عامل می‌مانند.")}</Notice>}
          {tab === "about" && <dl className="grid grid-cols-[160px_1fr] gap-y-2 text-[13px]"><dt className="text-fg-3">Version</dt><dd className="num">{be.health?.version ?? "1.0.0"}</dd><dt className="text-fg-3">UI</dt><dd>React 19 · Vite · Tailwind 4 · ECharts 5</dd><dt className="text-fg-3">Glass</dt><dd>@glass-hq/liquid-glass 0.0.2 (MIT)</dd><dt className="text-fg-3">Fonts</dt><dd>Vazirmatn (OFL-1.1), Inter (OFL-1.1)</dd><dt className="text-fg-3">{L("Disclaimer", "سلب مسئولیت")}</dt><dd>{L("Not financial advice. Live trading is off.", "توصیه مالی نیست. معامله واقعی خاموش است.")}</dd></dl>}
        </Card>
      </div>
    </div>
  );
}
