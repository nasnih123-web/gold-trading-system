import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { Bell, ChevronsLeft, ChevronsRight, CircleUser, Command, Database, Globe, Languages, Menu as MenuIcon, Moon, OctagonX, PlugZap, Search, Server, Sun, X, Bot, Wifi } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { GROUPS, NAV } from "@/app/nav";
import { Glass, useGlass } from "@/design-system/glass";
import { Menu } from "@/design-system/menu";
import { Badge, Button, Modal, Notice } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend, useClock, useMediaQuery } from "@/hooks/useBackend";
import { useApi } from "@/hooks/useApi";
import { apiPost, SESSION_KEY, type AccountRow, type ConnectorRow, type ExecStatus, type NotificationRow } from "@/services/api";
import { CommandPalette } from "./CommandPalette";

function Logo({ compact }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <div className="flex items-center gap-2.5">
      <svg width="30" height="30" viewBox="0 0 64 64" aria-hidden><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#F2D98A" /><stop offset="1" stopColor="#A9853A" /></linearGradient></defs><rect width="64" height="64" rx="16" fill="var(--surface-3)" /><path d="M14 44 L24 22 H40 L50 44 Z" fill="url(#lg)" /></svg>
      {!compact && <div className="leading-tight"><div className="text-[13.5px] font-bold tracking-tight">Gold Trading</div><div className="text-[10.5px] text-fg-3">{t("appName")}</div></div>}
    </div>
  );
}

function Sidebar({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const { t } = useI18n();
  const { prefs, set } = usePrefs();
  return (
    <Glass as="nav" aria-label="Main" radius={22} className="flex h-full flex-col overflow-hidden">
      <div className={`flex h-[60px] items-center ${collapsed ? "justify-center" : "px-4"}`}><Logo compact={collapsed} /></div>
      <div className="flex-1 overflow-y-auto overflow-x-hidden px-2.5 pb-3">
        {GROUPS.map((g) => (
          <div key={g} className="mt-3 first:mt-0">
            {!collapsed && <div className="px-2.5 pb-1 text-[10.5px] font-semibold uppercase tracking-wider text-fg-3">{t(g)}</div>}
            {collapsed && <div className="mx-auto my-2 h-px w-6 bg-[var(--glass-border)]" />}
            {NAV.filter((n) => n.group === g).map((n) => (
              <NavLink key={n.path} to={n.path} end={n.path === "/"} onClick={onNavigate} title={collapsed ? t(n.key) : undefined}
                className={({ isActive }) => `group relative mb-0.5 flex h-9 items-center gap-3 rounded-[11px] text-[13.5px] transition-all duration-200 ${collapsed ? "justify-center" : "px-2.5"} ${isActive ? "bg-[var(--gold-soft)] font-semibold text-gold" : "text-fg-2 hover:bg-surface-2/70 hover:text-fg"}`}>
                {({ isActive }) => (<>
                  {isActive && <span className="absolute start-0 top-2 bottom-2 w-[3px] rounded-full bg-gold" />}
                  <span className="shrink-0">{n.icon}</span>
                  {!collapsed && <span className="truncate">{t(n.key)}</span>}
                </>)}
              </NavLink>
            ))}
          </div>
        ))}
      </div>
      <div className="border-t border-[var(--glass-border)] p-2.5">
        <button type="button" onClick={() => set("sidebarCollapsed", !prefs.sidebarCollapsed)} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className={`flex h-9 w-full items-center gap-3 rounded-[11px] text-[12.5px] text-fg-3 hover:bg-surface-2/70 hover:text-fg ${collapsed ? "justify-center" : "px-2.5"}`}>
          {collapsed ? <ChevronsRight size={17} className="rtl:rotate-180" /> : <ChevronsLeft size={17} className="rtl:rotate-180" />}
          {!collapsed && (prefs.lang === "fa" ? "جمع کردن منو" : "Collapse")}
        </button>
      </div>
    </Glass>
  );
}

function StatusDot({ s }: { s: "up" | "down" | "demo" | "off" | "checking" }) {
  const c = { up: "bg-pos", down: "bg-neg", demo: "bg-warn", off: "bg-fg-3", checking: "bg-fg-3 live-dot" }[s];
  return <span className={`inline-block h-2 w-2 rounded-full ${c}`} aria-hidden />;
}

export function EmergencyControl() {
  const { L, t } = useI18n();
  const [open, setOpen] = useState(false);
  const [confirmClose, setConfirmClose] = useState(false);
  const st = useApi<ExecStatus>(open ? "/execution/status" : null);
  const act = async (action: string, name: string) => {
    try {
      const r = await apiPost<Record<string, unknown>>(`/execution/emergency/${action}`, {});
      const detail = action === "cancel-pending" ? `${r.cancelled_orders ?? 0} ${L("orders cancelled", "سفارش لغو شد")}`
        : action === "close-all" ? `${(r.closed_positions as string[] | undefined)?.length ?? 0} ${L("paper positions closed", "موقعیت کاغذی بسته شد")}` : "";
      toast({ kind: "warn", title: name, body: `${detail} ${L("Paper trading only - no live broker is connected.", "فقط معاملات کاغذی - هیچ بروکر واقعی متصل نیست.")}` });
      st.reload();
    } catch (e) {
      toast({ kind: "warn", title: name, body: String((e as Error).message) });
    }
    setConfirmClose(false);
  };
  const stopped = !!st.data?.emergency?.stop_new_trades;
  return (
    <>
      <Button variant="danger" size="sm" icon={<OctagonX size={15} />} onClick={() => setOpen(true)} aria-label={L("Emergency controls", "کنترل اضطراری")}><span className="hidden lg:inline">{t("emergency")}</span></Button>
      <Modal open={open} onClose={() => { setOpen(false); setConfirmClose(false); }} title={L("Emergency controls", "کنترل‌های اضطراری")} width={500}>
        <Notice tone="warn">{L("Three independent actions on PAPER trading. Live trading is off and this build has no live order adapter, so nothing is sent to a broker.", "سه عملیات مستقل روی معاملات کاغذی. معاملات واقعی خاموش است و این نسخه هیچ رابط سفارش واقعی ندارد؛ بنابراین چیزی به بروکر ارسال نمی‌شود.")}</Notice>
        {stopped && <div className="mt-3"><Notice tone="neg">{L("New trades are currently STOPPED.", "معاملات جدید اکنون متوقف است.")} <button className="ms-2 underline" onClick={() => act("resume", L("Resume", "ادامه"))}>{L("Resume", "ادامه")}</button></Notice></div>}
        <div className="mt-4 grid gap-2">
          {([
            ["stop-new-trades", L("Stop new trades", "توقف معاملات جدید"), L("Blocks every new paper order until you resume.", "هر سفارش کاغذی جدید را تا ادامه مسدود می‌کند.")],
            ["cancel-pending", L("Cancel pending orders", "لغو سفارش‌های در انتظار"), L("Cancels every pending paper order.", "همه سفارش‌های کاغذی معلق را لغو می‌کند.")],
            ["close-all", L("Close all positions", "بستن همه موقعیت‌ها"), L("Closes every open paper position at the current quote. Asks again.", "همه موقعیت‌های کاغذی باز را با قیمت فعلی می‌بندد. دوباره می‌پرسد.")],
          ] as const).map(([k, a, d]) => (
            <button key={k} type="button" onClick={() => (k === "close-all" && !confirmClose ? setConfirmClose(true) : act(k, a))} className="flex items-center justify-between gap-3 rounded-[12px] border border-neg/25 bg-[var(--neg-soft)] px-4 py-3 text-start hover:border-neg/50">
              <div><div className="text-[13.5px] font-semibold text-neg">{k === "close-all" && confirmClose ? L("Click again to close all", "برای بستن همه دوباره کلیک کنید") : a}</div><div className="text-[12px] text-fg-3">{d}</div></div>
              <OctagonX size={18} className="text-neg" />
            </button>
          ))}
        </div>
      </Modal>
    </>
  );
}

function Topbar({ onOpenPalette, onOpenDrawer, mobile }: { onOpenPalette: () => void; onOpenDrawer: () => void; mobile: boolean }) {
  const { t, L } = useI18n();
  const { prefs, set } = usePrefs();
  const nav = useNavigate();
  const be = useBackend();
  const accs = useApi<AccountRow[]>(be.status === "up" ? "/accounts" : null, 30000);
  const list = accs.data ?? [];
  const acc = list.find((a) => a.id === prefs.accountId) ?? list[0];
  const notes = useApi<NotificationRow[]>(be.status === "up" ? "/notifications?unread_only=true&limit=99" : null, 15000);
  const unread = notes.data?.length ?? 0;
  const conns = useApi<ConnectorRow[]>(be.status === "up" ? "/settings/connectors" : null, 60000);
  const mt5 = conns.data?.find((c) => c.kind === "broker");
  const signOut = () => { sessionStorage.removeItem(SESSION_KEY); location.reload(); };
  return (
    <Glass as="header" radius={20} className="flex h-[60px] items-center gap-2 px-3">
      {mobile && <Button variant="ghost" size="sm" aria-label={L("Open menu", "باز کردن منو")} onClick={onOpenDrawer}><MenuIcon size={18} /></Button>}
      {mobile && <Logo compact />}
      <button type="button" onClick={onOpenPalette} className="flex h-9 min-w-[36px] flex-1 items-center gap-2 rounded-[11px] border border-[var(--glass-border)] bg-surface/40 px-3 text-[13px] text-fg-3 hover:text-fg-2 md:max-w-[380px]" aria-label={L("Open command palette", "باز کردن جست‌وجوی سراسری")}>
        <Search size={15} className="shrink-0" /><span className="hidden truncate sm:inline">{t("search")}</span>
        <kbd className="num ms-auto hidden rounded-md border border-line px-1.5 text-[10.5px] sm:inline-flex items-center gap-0.5"><Command size={10} />K</kbd>
      </button>
      <div className="ms-auto flex items-center gap-1.5">
        <div className="hidden items-center gap-1.5 xl:flex">
          <Badge tone="warn">{L("PAPER · LIVE OFF", "کاغذی · واقعی خاموش")}</Badge>
          <Badge tone={mt5?.status === "CONNECTED" ? "pos" : "neutral"}><PlugZap size={11} />MT5: {mt5 ? mt5.status.toLowerCase().replace("_", " ") : t("notConfigured")}</Badge>
          <Badge tone={be.status === "up" ? "pos" : be.status === "down" ? "neg" : "neutral"}><StatusDot s={be.status === "up" ? "up" : be.status === "down" ? "down" : "checking"} />API</Badge>
        </div>
        <Menu label={L("Select account", "انتخاب حساب")} trigger={
          <span className="hidden h-9 items-center gap-2 rounded-[11px] px-2.5 text-[12.5px] text-fg-2 hover:bg-surface-2/70 md:flex">
            <span className="max-w-[150px] truncate font-medium text-fg">{acc ? acc.alias : L("No account", "بدون حساب")}</span>
          </span>}
          items={list.length ? list.map((a) => ({ label: `${a.alias} · ${a.account_type}`, active: a.id === acc?.id, onSelect: () => set("accountId", a.id) }))
            : [{ label: L("Create an account…", "ایجاد حساب…"), onSelect: () => nav("/accounts") }]} />
        <EmergencyControl />
        <Button variant="ghost" size="sm" aria-label={`${t("notifications")} (${unread})`} onClick={() => nav("/notifications")} className="relative">
          <Bell size={17} />{unread > 0 && <span className="num absolute -top-0.5 end-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-gold px-1 text-[10px] font-bold text-[#0B1017]">{unread}</span>}
        </Button>
        <Menu label={L("Language", "زبان")} trigger={<span className="flex h-8 w-9 items-center justify-center rounded-[10px] text-fg-2 hover:bg-surface-2/70"><Languages size={17} /></span>}
          items={[{ label: "فارسی", active: prefs.lang === "fa", onSelect: () => set("lang", "fa") }, { label: "English", active: prefs.lang === "en", onSelect: () => set("lang", "en") }]} />
        <Button variant="ghost" size="sm" aria-label={L("Toggle theme", "تغییر تم")} onClick={() => set("theme", prefs.theme === "dark" ? "light" : "dark")}>
          {prefs.theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
        </Button>
        <Menu label={L("User menu", "منوی کاربر")} trigger={<span className="flex h-8 w-9 items-center justify-center rounded-[10px] text-fg-2 hover:bg-surface-2/70"><CircleUser size={18} /></span>}
          items={[{ label: t("settings"), onSelect: () => nav("/settings") }, { label: L("Run onboarding again", "اجرای مجدد راهنمای شروع"), onSelect: () => set("onboarded", false) },
            { separator: true, label: "" }, { label: L("Sign out (web panel)", "خروج (پنل وب)"), disabled: !sessionStorage.getItem(SESSION_KEY), onSelect: signOut }]} />
      </div>
    </Glass>
  );
}

function StatusBar() {
  const { L, fmtDate } = useI18n();
  const be = useBackend();
  const now = useClock();
  const { engine } = useGlass();
  const db = be.health?.components.find((c) => c.name === "database")?.status;
  const comp = (n: string) => be.health?.components.find((c) => c.name === n)?.status?.replace("_", " ");
  const items: [ReactNode, string, "up" | "down" | "demo" | "off" | "checking"][] = [
    [<Server size={12} key="s" />, `Backend: ${be.status}`, be.status === "up" ? "up" : be.status === "down" ? "down" : "checking"],
    [<Database size={12} key="d" />, `DB: ${db ?? "—"}`, db === "up" ? "up" : db ? "down" : "off"],
    [<PlugZap size={12} key="m" />, `MT5: ${comp("mt5_connector") ?? "—"}`, comp("mt5_connector") === "connected" ? "up" : "off"],
    [<Wifi size={12} key="f" />, `${L("Data", "داده")}: ${comp("market_data") ?? "—"}`, comp("market_data") === "manual" ? "up" : "demo"],
    [<Bot size={12} key="a" />, `AI: ${comp("ai_provider") ?? "—"}`, comp("ai_provider") === "configured" ? "up" : "off"],
    [<Globe size={12} key="g" />, `Glass: ${engine}`, engine === "active" ? "up" : "demo"],
  ];
  return (
    <Glass as="footer" radius={14} className="hidden h-[30px] items-center gap-4 overflow-hidden px-3 text-[11px] text-fg-3 md:flex">
      {items.map(([ic, label, s], i) => <span key={i} className="flex items-center gap-1.5 whitespace-nowrap"><StatusDot s={s} />{ic}<span className="num">{label}</span></span>)}
      <span className="ms-auto flex items-center gap-3 whitespace-nowrap">
        <span>{L("Updated", "به‌روزرسانی")}: <span className="num">{be.checkedAt ? be.checkedAt.toLocaleTimeString("en-GB") : "—"}</span></span>
        <span className="num">{fmtDate(now)}</span>
        <span className="num">UTC {now.toISOString().slice(11, 19)}</span>
      </span>
    </Glass>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const { prefs } = usePrefs();
  const mobile = useMediaQuery("(max-width: 767px)");
  const tablet = useMediaQuery("(max-width: 1100px)");
  const [palette, setPalette] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const loc = useLocation();
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((p) => !p); } };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, []);
  useEffect(() => { setDrawer(false); }, [loc.pathname]);
  const collapsed = prefs.sidebarCollapsed || (tablet && !mobile);
  const sw = mobile ? 0 : collapsed ? 72 : 240;
  return (
    <div className="flex h-full gap-3 p-3" style={{ ["--sw" as string]: `${sw}px` }}>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-[200] focus:rounded-lg focus:bg-surface focus:p-2">Skip to content</a>
      {!mobile && <div className="shrink-0 transition-[width] duration-300" style={{ width: sw }}><Sidebar collapsed={collapsed} /></div>}
      {mobile && drawer && (
        <div className="fixed inset-0 z-[80]">
          <div className="absolute inset-0 bg-black/50" onClick={() => setDrawer(false)} aria-hidden />
          <div className="pop-in absolute inset-y-3 start-3 w-[260px]">
            <button type="button" aria-label="Close menu" onClick={() => setDrawer(false)} className="absolute -end-11 top-2 rounded-full bg-surface p-2"><X size={16} /></button>
            <Sidebar collapsed={false} onNavigate={() => setDrawer(false)} />
          </div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <Topbar onOpenPalette={() => setPalette(true)} onOpenDrawer={() => setDrawer(true)} mobile={mobile} />
        <main id="main" tabIndex={-1} className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden rounded-[18px] focus:outline-none">
          <div key={loc.pathname} className="page-enter mx-auto max-w-[1680px] pb-6">{children}</div>
        </main>
        <StatusBar />
      </div>
      <CommandPalette open={palette} onClose={() => setPalette(false)} />
    </div>
  );
}
