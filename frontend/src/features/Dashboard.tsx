import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Card, DataTable, Delta, PageHeader, Segmented, Stat, Notice } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { accounts, equityCurve, instruments, news, positions, quote, signals, strategies, trades } from "@/mocks/data";
import { useBackend, useTick } from "@/hooks/useBackend";

type Range = "1d" | "y" | "7d" | "30d" | "90d" | "1y" | "custom";

export default function Dashboard() {
  const { L, t, fmtMoney, fmtNum, fmtDate, lang } = useI18n();
  const { prefs } = usePrefs();
  const nav = useNavigate();
  const [range, setRange] = useState<Range>("30d");
  const tick = useTick(4000);
  const be = useBackend();
  const acc = accounts.find((a) => a.id === prefs.accountId) ?? accounts[0];
  const usd = acc.ccy === "USD";
  const m = (v: number) => fmtMoney(v, acc.ccy, usd ? 2 : 0);
  const days = { "1d": 2, y: 3, "7d": 7, "30d": 30, "90d": 90, "1y": 120, custom: 60 }[range];
  const eq = useMemo(() => equityCurve(120).slice(-days), [days]);
  const disconnected = acc.status === "disconnected";

  return (
    <div>
      <PageHeader title={t("dashboard")} subtitle={`${acc.alias} · ${L("Environment", "محیط")}: ${prefs.env.toUpperCase()}`}
        actions={<Segmented label={L("Range", "بازه")} size="sm" value={range} onChange={setRange} options={[
          { value: "1d", label: L("Today", "امروز") }, { value: "y", label: L("Yesterday", "دیروز") }, { value: "7d", label: "7D" },
          { value: "30d", label: "30D" }, { value: "90d", label: "90D" }, { value: "1y", label: "1Y" }, { value: "custom", label: L("Custom", "سفارشی") }]} />} />
      {disconnected && <div className="mb-4"><Notice tone="warn">{L("This account is not connected. Values are zero until a broker connector exists (Phase 1+).", "این حساب متصل نیست. تا ایجاد اتصال بروکر (فاز بعد) مقادیر صفر است.")}</Notice></div>}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5 2xl:grid-cols-9">
        <Stat label={L("Total Balance", "موجودی کل")} value={m(acc.balance)} />
        <Stat label={L("Equity", "اکوئیتی")} value={m(acc.equity)} />
        <Stat label={L("Free Margin", "مارجین آزاد")} value={m(acc.free)} />
        <Stat label={L("Used Margin", "مارجین مصرفی")} value={m(acc.margin)} />
        <Stat label={L("Today's P&L", "سود/زیان امروز")} value={m(acc.pnl)} tone={acc.pnl >= 0 ? "pos" : "neg"} delta={usd ? "+0.75%" : "+0.87%"} />
        <Stat label={L("Monthly P&L", "سود/زیان ماه")} value={m(usd ? 2.94 : 32_000_000)} tone="pos" delta="+3.1%" />
        <Stat label={L("Realized P&L", "سود/زیان محقق")} value={m(usd ? 2.21 : 20_000_000)} />
        <Stat label={L("Unrealized P&L", "سود/زیان باز")} value={m(usd ? 0.73 : 12_000_000)} />
        <Stat label={L("Current Drawdown", "افت سرمایه فعلی")} value="2.4%" tone="neg" delta={L("max 6.8%", "بیشینه ۶٫۸٪")} />
      </div>

      <div className="mt-3 grid gap-3 xl:grid-cols-3">
        <Card title={L("Equity Curve", "منحنی اکوئیتی")} demo className="xl:col-span-2">
          <EChart ariaLabel="Equity curve (demo)" height={260} option={(c) => ({
            grid: { left: 48, right: 16, top: 16, bottom: 28 },
            xAxis: { type: "time", ...baseAxis(c), splitLine: { show: false } }, yAxis: { type: "value", scale: true, ...baseAxis(c) },
            tooltip: { trigger: "axis" },
            series: [{ type: "line", data: eq, showSymbol: false, smooth: 0.25, lineStyle: { color: c.gold, width: 2 },
              areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: c.gold + "55" }, { offset: 1, color: c.gold + "00" }] } } }],
          })} />
        </Card>
        <Card title={L("Asset Allocation", "تخصیص دارایی")} demo>
          <EChart ariaLabel="Allocation (demo)" height={260} option={(c) => ({
            tooltip: { trigger: "item" },
            series: [{ type: "pie", radius: ["58%", "80%"], padAngle: 2, itemStyle: { borderRadius: 6 }, label: { color: c.text, fontSize: 11 },
              data: [{ name: "XAUUSD", value: 62, itemStyle: { color: c.gold } }, { name: "XAGUSD", value: 8, itemStyle: { color: c.teal } },
                { name: lang === "fa" ? "سکه" : "Coins", value: 20, itemStyle: { color: c.warn } }, { name: lang === "fa" ? "نقد" : "Cash", value: 10, itemStyle: { color: c.text } }] }],
          })} />
        </Card>
      </div>

      <div className="mt-3 grid gap-3 lg:grid-cols-3">
        <Card title={L("Daily Performance", "عملکرد روزانه")} demo>
          <EChart ariaLabel="Daily performance (demo)" height={200} option={(c) => ({
            grid: { left: 36, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: eq.slice(-14).map((d) => new Date(d[0]).getUTCDate()), ...baseAxis(c) },
            yAxis: { type: "value", ...baseAxis(c) }, tooltip: { trigger: "axis" },
            series: [{ type: "bar", barWidth: "55%", data: eq.slice(-14).map((d, i, a) => { const v = i ? +(d[1] - a[i - 1][1]).toFixed(2) : 0; return { value: v, itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } }; }) }],
          })} />
        </Card>
        <Card title={L("Monthly Performance", "عملکرد ماهانه")} demo>
          <EChart ariaLabel="Monthly performance (demo)" height={200} option={(c) => ({
            grid: { left: 36, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: ["Aug", "Sep", "Oct", "Nov", "Dec"], ...baseAxis(c) },
            yAxis: { type: "value", ...baseAxis(c), axisLabel: { ...baseAxis(c).axisLabel, formatter: "{value}%" } }, tooltip: { trigger: "axis" },
            series: [{ type: "bar", barWidth: "45%", data: [1.2, -2.1, 3.4, 0.8, 3.1].map((v) => ({ value: v, itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } })) }],
          })} />
        </Card>
        <Card title={L("P/L Distribution", "توزیع سود و زیان")} demo>
          <EChart ariaLabel="PnL distribution (demo)" height={200} option={(c) => ({
            grid: { left: 36, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: ["<-1.5", "-1", "-0.5", "0", "0.5", "1", "1.5", ">2"], ...baseAxis(c) },
            yAxis: { type: "value", ...baseAxis(c) },
            series: [{ type: "bar", barWidth: "70%", data: [1, 3, 5, 0, 4, 5, 3, 2].map((v, i) => ({ value: v, itemStyle: { color: i < 4 ? c.neg : c.pos, borderRadius: 3 } })) }],
          })} />
        </Card>
      </div>

      <div className="mt-3 grid gap-3 xl:grid-cols-3">
        <Card title={L("Open Positions", "موقعیت‌های باز")} demo className="xl:col-span-2" bodyClass="p-0" actions={<button className="text-[12px] text-gold hover:underline" onClick={() => nav("/trades")}>{L("Manage", "مدیریت")}</button>}>
          <DataTable caption="Open positions" rowKey={(r) => r.id} rows={positions} dense columns={[
            { key: "s", header: L("Symbol", "نماد"), render: (r) => <span className="font-semibold">{r.symbol}</span>, sort: (r) => r.symbol },
            { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
            { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => fmtNum(r.vol) },
            { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => fmtNum(r.entry) },
            { key: "c", header: L("Current", "فعلی"), num: true, render: (r) => fmtNum(r.cur) },
            { key: "p", header: "P&L", num: true, render: (r) => <Delta v={r.pnl} />, sort: (r) => r.pnl },
          ]} />
        </Card>
        <Card title={L("Market Overview", "نمای بازار")} demo bodyClass="p-2">
          {instruments.slice(0, 7).map((i) => { const q = quote(i, tick); return (
            <button key={i.symbol} onClick={() => nav(`/chart?symbol=${i.symbol}`)} className="flex w-full items-center justify-between rounded-[10px] px-2.5 py-2 text-start hover:bg-surface-2">
              <div><div className="text-[13px] font-semibold">{i.symbol}</div><div className="text-[11.5px] text-fg-3">{lang === "fa" ? i.fa : i.en}</div></div>
              <div className="text-end"><div className="num text-[13px]">{fmtNum(q.last, i.digits)}</div><Delta v={q.chgPct} pct /></div>
            </button>); })}
        </Card>
      </div>

      <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <Card title={L("Recent Trades", "معاملات اخیر")} demo bodyClass="p-2">
          {trades.slice(0, 5).map((r) => <div key={r.id} className="flex items-center justify-between px-2 py-1.5 text-[12.5px]"><span>{r.symbol} <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge></span><Delta v={r.pnl} /></div>)}
        </Card>
        <Card title={L("Active Strategies", "استراتژی‌های فعال")} demo bodyClass="p-2">
          {strategies.filter((s) => s.status !== "archived").map((s) => <div key={s.id} className="flex items-center justify-between px-2 py-1.5 text-[12.5px]"><span className="truncate">{s.name} <span className="text-fg-3">v{s.version}</span></span><Badge tone={s.status === "paper" ? "teal" : "neutral"}>{s.status}</Badge></div>)}
        </Card>
        <Card title={L("Recent Signals", "سیگنال‌های اخیر")} demo bodyClass="p-2">
          {signals.map((s) => <div key={s.id} className="px-2 py-1.5 text-[12.5px]"><div className="flex justify-between"><span>{s.symbol} <Badge tone={s.dir === "BUY" ? "pos" : "neg"}>{s.dir}</Badge></span><span className="num text-fg-3">{Math.round(s.conf * 100)}%</span></div><div className="text-[11px] text-fg-3">{s.strategy}</div></div>)}
        </Card>
        <Card title={L("Economic News", "اخبار اقتصادی")} demo bodyClass="p-2">
          {news.slice(0, 3).map((n) => <div key={n.id} className="px-2 py-1.5"><div className="line-clamp-2 text-[12.5px]">{n.title[lang]}</div><div className="text-[11px] text-fg-3">{n.source} · <span className="num">{fmtDate(n.at)}</span></div></div>)}
        </Card>
      </div>

      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <Card title={L("AI Insights", "بینش هوش مصنوعی")}>
          <Notice tone="teal">{L("No AI provider is configured. Insights will appear here in Phase 1 and are always shown with their source model and timestamp.", "هیچ ارائه‌دهنده AI پیکربندی نشده است. بینش‌ها در فاز یک همراه با نام مدل و زمان نمایش داده می‌شوند.")}</Notice>
        </Card>
        <Card title={L("System Health", "سلامت سامانه")}>
          <div className="space-y-1.5 text-[12.5px]">
            <Row k="Backend API" v={be.status} ok={be.status === "up"} />
            {(be.health?.components ?? []).filter((c) => c.name !== "backend").map((c) => <Row key={c.name} k={c.name} v={c.status} ok={c.status === "up"} />)}
            <Row k={L("Trading", "معاملات")} v={L("LOCKED", "قفل")} ok={false} />
          </div>
        </Card>
        <Card title={L("Data Provider Status", "وضعیت منابع داده")}>
          <div className="space-y-1.5 text-[12.5px]">
            <Row k="demo-synthetic" v="DEMO" ok />
            <Row k="MetaTrader 5" v={t("notConfigured")} ok={false} />
            <Row k={L("Iranian market providers", "منابع بازار ایران")} v={t("notConfigured")} ok={false} />
          </div>
        </Card>
      </div>
    </div>
  );
}

function Row({ k, v, ok }: { k: string; v: string; ok: boolean }) {
  return <div className="flex items-center justify-between rounded-lg bg-surface-2 px-3 py-2"><span className="text-fg-2">{k}</span><span className={`num flex items-center gap-1.5 ${ok ? "text-pos" : "text-warn"}`}><span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-pos" : "bg-warn"}`} />{v}</span></div>;
}
