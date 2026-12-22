import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useI18n } from "@/i18n";
import { Badge, Card, DataTable, Delta, DemoBadge, Notice, PageHeader, Segmented, Stat, StateView } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { useBackend } from "@/hooks/useBackend";
import { useApi } from "@/hooks/useApi";
import type { ConnectorRow, LedgerRow, PositionRow, QuoteRow, SignalRow, StrategyRow } from "@/services/api";
import { OfflineNotice, useAccounts } from "./common";

type Range = "1d" | "y" | "7d" | "30d" | "90d" | "1y" | "all";
const DAY = 86_400_000;

export default function Dashboard() {
  const { L, t, fmtNum, fmtDate } = useI18n();
  const nav = useNavigate();
  const be = useBackend();
  const [range, setRange] = useState<Range>("30d");
  const accs = useAccounts();
  const acc = accs.selected;
  const on = accs.online;
  const aq = acc ? `account_id=${acc.id}` : "";
  const open = useApi<PositionRow[]>(on && acc ? `/execution/positions?status=OPEN&${aq}` : null, 8000);
  const closed = useApi<PositionRow[]>(on && acc ? `/execution/positions?status=CLOSED&${aq}` : null, 30000);
  const ledger = useApi<LedgerRow[]>(on && acc ? `/ledger?${aq}` : null, 30000);
  const quotes = useApi<QuoteRow[]>(on ? "/market/quotes" : null, 8000);
  const strategies = useApi<StrategyRow[]>(on ? "/strategies" : null);
  const signals = useApi<SignalRow[]>(on ? "/signals?limit=6" : null, 30000);
  const conns = useApi<ConnectorRow[]>(on ? "/settings/connectors" : null, 60000);

  const now = Date.now();
  const from = { "1d": now - DAY, y: now - 2 * DAY, "7d": now - 7 * DAY, "30d": now - 30 * DAY, "90d": now - 90 * DAY, "1y": now - 365 * DAY, all: 0 }[range];
  const to = range === "y" ? now - DAY : now;
  const inRange = (iso: string | null) => { if (!iso) return false; const x = Date.parse(iso); return x >= from && x <= to; };
  const closedR = (closed.data ?? []).filter((p) => inRange(p.closed_at));
  const realized = closedR.reduce((a, p) => a + Number(p.realized_pnl ?? 0), 0);
  const today = (closed.data ?? []).filter((p) => p.closed_at && Date.parse(p.closed_at) >= now - DAY).reduce((a, p) => a + Number(p.realized_pnl ?? 0), 0);
  const month = (closed.data ?? []).filter((p) => p.closed_at && Date.parse(p.closed_at) >= now - 30 * DAY).reduce((a, p) => a + Number(p.realized_pnl ?? 0), 0);
  const curve = useMemo(() => {
    const rows = [...(ledger.data ?? [])].sort((a, b) => a.occurred_at.localeCompare(b.occurred_at));
    let v = 0; return rows.map((r) => { v += Number(r.amount); return [Date.parse(r.occurred_at), +v.toFixed(2)] as [number, number]; });
  }, [ledger.data]);
  const peak = curve.reduce((m, [, v]) => Math.max(m, v), 0);
  const balance = acc ? Number(acc.balance) : 0;
  const dd = peak > 0 ? ((peak - Math.min(balance, peak)) / peak) * 100 : 0;
  const daily = useMemo(() => {
    const m = new Map<string, number>();
    for (const p of closedR) { const k = (p.closed_at ?? "").slice(0, 10); m.set(k, (m.get(k) ?? 0) + Number(p.realized_pnl ?? 0)); }
    return [...m.entries()].sort();
  }, [closedR]);
  const alloc = useMemo(() => {
    const m = new Map<string, number>();
    for (const p of open.data ?? []) m.set(p.symbol, (m.get(p.symbol) ?? 0) + Number(p.volume) * Number(p.entry_price));
    return [...m.entries()];
  }, [open.data]);
  const m = (v: number) => (acc ? `${fmtNum(v, 2)} ${acc.currency}` : "—");
  const hasAcc = !!acc;
  const empty = (msg: string) => <StateView kind="empty" title={t("noData")} body={msg} />;
  const noAcc = L("Create a PAPER or MANUAL account to see real figures here.", "برای دیدن ارقام واقعی یک حساب کاغذی یا دستی بسازید.");

  return (
    <div>
      <PageHeader demo={!!acc?.demo_derived} title={t("dashboard")} subtitle={acc ? `${acc.alias} · ${acc.account_type} · ${acc.data_source}` : L("No account yet", "هنوز حسابی نیست")}
        actions={<Segmented label={L("Range", "بازه")} size="sm" value={range} onChange={setRange} options={[
          { value: "1d", label: L("Today", "امروز") }, { value: "y", label: L("Yesterday", "دیروز") }, { value: "7d", label: "7D" },
          { value: "30d", label: "30D" }, { value: "90d", label: "90D" }, { value: "1y", label: "1Y" }, { value: "all", label: L("All", "همه") }]} />} />
      <OfflineNotice />
      {on && !hasAcc && !accs.loading && <div className="mb-3"><Notice tone="gold">{noAcc} <button className="ms-1 underline" onClick={() => nav("/accounts")}>{L("Accounts", "حساب‌ها")}</button></Notice></div>}
      {acc?.account_type === "PAPER" && <div className="mb-3"><Notice tone="teal">{L("Paper account: balances and P&L are simulated, not real money.", "حساب کاغذی: موجودی و سود/زیان شبیه‌سازی‌شده است، نه پول واقعی.")}</Notice></div>}
      {acc?.demo_derived && <div className="mb-3"><Notice tone="warn">{L("DEMO provenance: balance, equity and P&L of this account were derived from synthetic DEMO quotes - not market results.", "منشأ DEMO: موجودی، اکوئیتی و سود/زیان این حساب از قیمت‌های نمایشی (DEMO) به دست آمده - نتیجه بازار واقعی نیست.")}</Notice></div>}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5 2xl:grid-cols-9">
        <Stat label={L("Total Balance", "موجودی کل")} value={m(balance)} />
        <Stat label={L("Equity", "اکوئیتی")} value={acc?.equity != null ? m(Number(acc.equity)) : "—"} hint={acc && acc.equity == null ? L("UNVERIFIED: a quote is stale or a spec is missing", "تأییدنشده: قیمت قدیمی یا مشخصات ناقص") : undefined} />
        <Stat label={L("Free Margin", "مارجین آزاد")} value={acc?.free_margin != null ? m(Number(acc.free_margin)) : "—"} hint={acc?.free_margin == null ? L("Needs complete specs and fresh quotes (paper) or a broker connector", "نیازمند مشخصات کامل و قیمت تازه (کاغذی) یا اتصال بروکر") : undefined} />
        <Stat label={L("Used Margin", "مارجین مصرفی")} value={acc?.used_margin != null ? m(Number(acc.used_margin)) : "—"} hint={acc?.used_margin == null ? L("Needs complete specs and fresh quotes (paper) or a broker connector", "نیازمند مشخصات کامل و قیمت تازه (کاغذی) یا اتصال بروکر") : undefined} />
        <Stat label={L("Today's P&L", "سود/زیان امروز")} value={hasAcc ? m(today) : "—"} tone={today >= 0 ? "pos" : "neg"} />
        <Stat label={L("Monthly P&L", "سود/زیان ماه")} value={hasAcc ? m(month) : "—"} tone={month >= 0 ? "pos" : "neg"} />
        <Stat label={L("Realized P&L", "سود/زیان محقق")} value={hasAcc ? m(realized) : "—"} delta={L("selected range", "بازه انتخابی")} />
        <Stat label={L("Unrealized P&L", "سود/زیان باز")} value={acc?.unrealized_pnl != null ? m(Number(acc.unrealized_pnl)) : "—"} />
        <Stat label={L("Current Drawdown", "افت سرمایه فعلی")} value={hasAcc && peak > 0 ? `${fmtNum(dd, 1)}%` : "—"} />
      </div>
      <div className="mt-3 grid gap-3 xl:grid-cols-3">
        <Card title={L("Balance curve (ledger)", "منحنی موجودی (دفتر)")} className="xl:col-span-2">
          {curve.length > 1 ? <EChart ariaLabel="Balance curve" height={260} option={(c) => ({
            grid: { left: 56, right: 16, top: 16, bottom: 28 }, xAxis: { type: "time", ...baseAxis(c), splitLine: { show: false } }, yAxis: { type: "value", scale: true, ...baseAxis(c) },
            tooltip: { trigger: "axis" }, series: [{ type: "line", step: "end", data: curve, showSymbol: false, lineStyle: { color: c.gold, width: 2 } }] })} /> : empty(hasAcc ? L("The curve appears after deposits/trades are recorded.", "منحنی پس از ثبت واریز/معامله نمایش داده می‌شود.") : noAcc)}
        </Card>
        <Card title={L("Asset Allocation (open)", "تخصیص دارایی (باز)")}>
          {alloc.length ? <EChart ariaLabel="Allocation" height={260} option={(c) => ({ tooltip: { trigger: "item" },
            series: [{ type: "pie", radius: ["58%", "80%"], padAngle: 2, itemStyle: { borderRadius: 6 }, label: { color: c.text, fontSize: 11 },
              data: alloc.map(([k, v], i) => ({ name: k, value: +v.toFixed(2), itemStyle: { color: [c.gold, c.teal, c.warn, c.pos, c.neg][i % 5] } })) }] })} /> : empty(L("No open positions.", "موقعیت بازی نیست."))}
        </Card>
      </div>
      <div className="mt-3 grid gap-3 lg:grid-cols-3">
        <Card title={L("Daily Performance", "عملکرد روزانه")}>
          {daily.length ? <EChart ariaLabel="Daily performance" height={200} option={(c) => ({ grid: { left: 44, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: daily.map((d) => d[0].slice(5)), ...baseAxis(c) },
            yAxis: { type: "value", ...baseAxis(c) }, tooltip: { trigger: "axis" }, series: [{ type: "bar", barWidth: "55%", data: daily.map(([, v]) => ({ value: +v.toFixed(2), itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } })) }] })} /> : empty(L("No closed trades in range.", "در این بازه معامله بسته‌ای نیست."))}
        </Card>
        <Card title={L("Monthly Performance", "عملکرد ماهانه")}>
          {closedR.length ? (() => { const mm = new Map<string, number>(); closedR.forEach((p) => { const k = (p.closed_at ?? "").slice(0, 7); mm.set(k, (mm.get(k) ?? 0) + Number(p.realized_pnl ?? 0)); }); const rows = [...mm.entries()].sort();
            return <EChart ariaLabel="Monthly" height={200} option={(c) => ({ grid: { left: 44, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: rows.map((r) => r[0]), ...baseAxis(c) }, yAxis: { type: "value", ...baseAxis(c) },
              series: [{ type: "bar", barWidth: "45%", data: rows.map(([, v]) => ({ value: +v.toFixed(2), itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } })) }] })} />; })() : empty(L("No closed trades in range.", "در این بازه معامله بسته‌ای نیست."))}
        </Card>
        <Card title={L("P/L Distribution", "توزیع سود و زیان")}>
          {closedR.length ? <EChart ariaLabel="PnL distribution" height={200} option={(c) => ({ grid: { left: 36, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: closedR.map((_, i) => i + 1), ...baseAxis(c) }, yAxis: { type: "value", ...baseAxis(c) },
            series: [{ type: "bar", barWidth: "70%", data: closedR.map((p) => { const v = Number(p.realized_pnl ?? 0); return { value: v, itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } }; }) }] })} /> : empty(L("No closed trades in range.", "در این بازه معامله بسته‌ای نیست."))}
        </Card>
      </div>
      <div className="mt-3 grid gap-3 xl:grid-cols-3">
        <Card title={L("Open Positions", "موقعیت‌های باز")} className="xl:col-span-2" bodyClass="p-0" actions={<button className="text-[12px] text-gold hover:underline" onClick={() => nav("/trades")}>{L("Manage", "مدیریت")}</button>}>
          {(open.data ?? []).length ? <DataTable caption="Open positions" rowKey={(r) => r.id} rows={open.data ?? []} dense columns={[
            { key: "s", header: L("Symbol", "نماد"), render: (r) => <span className="font-semibold">{r.symbol}</span>, sort: (r) => r.symbol },
            { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.side === "BUY" ? "pos" : "neg"}>{r.side}</Badge> },
            { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => r.volume }, { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => r.entry_price },
            { key: "p", header: "P&L", num: true, render: (r) => <>{r.unrealized_pnl != null ? <Delta v={Number(r.unrealized_pnl)} /> : "—"}{r.demo_derived && <DemoBadge className="ms-1" />}</> }]} /> : empty(L("No open positions.", "موقعیت بازی نیست."))}
        </Card>
        <Card title={L("Market Overview", "نمای بازار")} bodyClass="p-2">
          {(quotes.data ?? []).slice(0, 8).map((q) => (
            <button key={q.symbol} onClick={() => nav(`/chart?symbol=${q.symbol}`)} className="flex w-full items-center justify-between rounded-[10px] px-2.5 py-2 text-start hover:bg-surface-2">
              <div><div className="text-[13px] font-semibold">{q.symbol}</div><div className="text-[11px]"><Badge tone={q.data_quality === "DEMO" ? "warn" : "teal"}>{q.data_quality}</Badge></div></div>
              <div className="text-end"><div className="num text-[13px]">{q.last_price != null ? fmtNum(Number(q.last_price), q.symbol === "XAUUSD" ? 2 : 0) : "—"}</div>{q.change_pct != null && <Delta v={Number(q.change_pct)} pct />}</div>
            </button>))}
          {!quotes.data && empty(L("Backend offline.", "Backend آفلاین است."))}
        </Card>
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <Card title={L("Recent Trades", "معاملات اخیر")} bodyClass="p-2">
          {(closed.data ?? []).slice(0, 5).map((r) => <div key={r.id} className="flex items-center justify-between px-2 py-1.5 text-[12.5px]"><span>{r.symbol} <Badge tone={r.side === "BUY" ? "pos" : "neg"}>{r.side}</Badge></span><Delta v={Number(r.realized_pnl ?? 0)} /></div>)}
          {!(closed.data ?? []).length && <p className="px-2 py-1.5 text-[12px] text-fg-3">{t("noData")}</p>}
        </Card>
        <Card title={L("Strategies", "استراتژی‌ها")} bodyClass="p-2">
          {(strategies.data ?? []).slice(0, 5).map((s) => <div key={s.id} className="flex items-center justify-between px-2 py-1.5 text-[12.5px]"><span className="truncate">{s.name} <span className="text-fg-3">v{s.version}</span></span><Badge tone="neutral">{s.execution_mode ?? s.status}</Badge></div>)}
          {!(strategies.data ?? []).length && <p className="px-2 py-1.5 text-[12px] text-fg-3">{t("noData")}</p>}
        </Card>
        <Card title={L("Recent Signals", "سیگنال‌های اخیر")} bodyClass="p-2">
          {(signals.data ?? []).map((s) => <div key={s.id} className="px-2 py-1.5 text-[12.5px]"><div className="flex justify-between"><span>{s.symbol} <Badge tone={s.direction === "BUY" ? "pos" : "neg"}>{s.direction}</Badge></span><Badge tone={s.data_class === "DEMO" ? "warn" : "teal"}>{s.data_class}</Badge></div><div className="text-[11px] text-fg-3">{s.strategy} · <span className="num">{fmtDate(s.bar_time)}</span></div></div>)}
          {!(signals.data ?? []).length && <p className="px-2 py-1.5 text-[12px] text-fg-3">{L("Scan a strategy in the Strategy Builder / Strategies page.", "در صفحه استراتژی‌ها یک استراتژی را اسکن کنید.")}</p>}
        </Card>
        <Card title={L("Economic News", "اخبار اقتصادی")} bodyClass="p-3"><p className="text-[12.5px] text-fg-3">{L("No news / calendar provider is configured. Nothing is shown rather than invented.", "هیچ منبع خبر/تقویم پیکربندی نشده است. چیزی نمایش داده نمی‌شود تا ساختگی نباشد.")}</p></Card>
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <Card title={L("AI Insights", "بینش هوش مصنوعی")}><Notice tone="teal">{(conns.data ?? []).some((c) => c.kind === "ai" && c.status === "CONFIGURED") ? L("An AI provider is configured: ask in the AI Intelligence Center.", "ارائه‌دهنده AI پیکربندی شده است: در مرکز هوش مصنوعی بپرسید.") : L("No AI provider key saved (Settings → AI Providers).", "کلید ارائه‌دهنده AI ذخیره نشده است (تنظیمات ← ارائه‌دهندگان AI).")}</Notice></Card>
        <Card title={L("System Health", "سلامت سامانه")}>
          <div className="space-y-1.5 text-[12.5px]">
            <Row k="Backend API" v={be.status} ok={be.status === "up"} />
            {(be.health?.components ?? []).filter((c) => c.name !== "backend").map((c) => <Row key={c.name} k={c.name} v={c.status} ok={["up", "connected", "configured", "manual", "enabled"].includes(c.status)} />)}
            <Row k={L("Live trading", "معاملات واقعی")} v={L("OFF / locked", "خاموش / قفل")} ok={false} />
          </div>
        </Card>
        <Card title={L("Data Provider Status", "وضعیت منابع داده")}>
          <div className="space-y-1.5 text-[12.5px]">{(conns.data ?? []).map((c) => <Row key={c.kind + c.name} k={`${c.kind} · ${c.name}`} v={c.status} ok={["CONNECTED", "CONFIGURED", "ENABLED"].includes(c.status)} />)}
            {!conns.data && <Row k="—" v={be.status} ok={false} />}</div>
        </Card>
      </div>
    </div>
  );
}

function Row({ k, v, ok }: { k: string; v: string; ok: boolean }) {
  return <div className="flex items-center justify-between rounded-lg bg-surface-2 px-3 py-2"><span className="text-fg-2">{k}</span><span className={`num flex items-center gap-1.5 ${ok ? "text-pos" : "text-warn"}`}><span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-pos" : "bg-warn"}`} />{v}</span></div>;
}
