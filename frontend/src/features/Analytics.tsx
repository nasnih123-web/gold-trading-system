import { useMemo, useState } from "react";
import { FileDown } from "lucide-react";
import { useI18n } from "@/i18n";
import { Button, Card, DataTable, PageHeader, Segmented, Stat, Notice, StateView } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { useApi } from "@/hooks/useApi";
import { OfflineNotice, useAccounts, n } from "@/features/common";
import type { PositionRow } from "@/services/api";

/** Analytics over CLOSED paper/manual positions recorded by the backend. Nothing is invented: no trades → empty state. */
type Group = "overall" | "symbol" | "account";

function isoWeek(d: Date) {
  const t = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
  const day = t.getUTCDay() || 7; t.setUTCDate(t.getUTCDate() + 4 - day);
  const y0 = new Date(Date.UTC(t.getUTCFullYear(), 0, 1));
  return `${t.getUTCFullYear()}-W${String(Math.ceil(((+t - +y0) / 86400000 + 1) / 7)).padStart(2, "0")}`;
}

export function metrics(pnl: number[]) {
  const wins = pnl.filter((x) => x > 0), losses = pnl.filter((x) => x < 0);
  const gw = wins.reduce((a, b) => a + b, 0), gl = Math.abs(losses.reduce((a, b) => a + b, 0));
  let peak = 0, cum = 0, mdd = 0;
  for (const p of pnl) { cum += p; peak = Math.max(peak, cum); mdd = Math.max(mdd, peak - cum); }
  return { count: pnl.length, winRate: pnl.length ? (wins.length / pnl.length) * 100 : NaN, pf: gl > 0 ? gw / gl : NaN,
    expectancy: pnl.length ? pnl.reduce((a, b) => a + b, 0) / pnl.length : NaN, net: cum, maxDd: mdd };
}

export default function Analytics() {
  const { L, t, fmtNum } = useI18n();
  const accs = useAccounts();
  const [by, setBy] = useState<Group>("overall");
  const closed = useApi<PositionRow[]>(accs.online ? "/execution/positions?status=CLOSED" : null, 30000);
  const rows = useMemo(() => (closed.data ?? []).filter((p) => p.closed_at && p.realized_pnl != null)
    .sort((a, b) => +new Date(a.closed_at!) - +new Date(b.closed_at!)), [closed.data]);
  const pnl = rows.map((r) => n(r.realized_pnl));
  const m = metrics(pnl);
  const alias = (id: string) => accs.list.find((a) => a.id === id)?.alias ?? id.slice(0, 8);
  const groups = useMemo(() => {
    if (by === "overall") return [];
    const map = new Map<string, number[]>();
    for (const r of rows) { const k = by === "symbol" ? r.symbol : alias(r.account_id); map.set(k, [...(map.get(k) ?? []), n(r.realized_pnl)]); }
    return [...map.entries()].map(([k, v]) => ({ k, ...metrics(v) }));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, by, accs.list]);
  const weekly = useMemo(() => { const w = new Map<string, number>(); for (const r of rows) { const k = isoWeek(new Date(r.closed_at!)); w.set(k, (w.get(k) ?? 0) + n(r.realized_pnl)); } return [...w.entries()].slice(-12); }, [rows]);
  const heat = useMemo(() => { const h = new Map<string, number>(); for (const r of rows) { const d = new Date(r.closed_at!); const wd = (d.getUTCDay() + 6) % 7; if (wd > 4) continue; const k = `${d.getUTCHours()}|${wd}`; h.set(k, (h.get(k) ?? 0) + n(r.realized_pnl)); } return [...h.entries()].map(([k, v]) => { const [x, y] = k.split("|").map(Number); return [x, y, +v.toFixed(2)]; }); }, [rows]);
  const maxAbs = Math.max(1, ...heat.map((x) => Math.abs(x[2])));
  const fmt = (v: number, d = 2) => (Number.isFinite(v) ? fmtNum(v, d) : "—");
  const exportCsv = () => {
    const head = "closed_at,account,symbol,side,volume,entry_price,close_price,realized_pnl,mode";
    const body = rows.map((r) => [r.closed_at, alias(r.account_id), r.symbol, r.side, r.volume, r.entry_price, r.close_price ?? "", r.realized_pnl ?? "", r.mode].join(","));
    const url = URL.createObjectURL(new Blob([[head, ...body].join("\n")], { type: "text/csv" }));
    const a = document.createElement("a"); a.href = url; a.download = "gts-closed-trades.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <div>
      <PageHeader title={t("analytics")} demo={false} subtitle={L("Computed from closed positions recorded by the local backend (paper and manual accounts).", "محاسبه‌شده از موقعیت‌های بسته ثبت‌شده در Backend محلی (حساب‌های کاغذی و دستی).")}
        actions={<><Segmented label="Group by" size="sm" value={by} onChange={setBy} options={[{ value: "overall", label: L("Overall", "کلی") }, { value: "symbol", label: L("Symbol", "نماد") }, { value: "account", label: L("Account", "حساب") }]} />
          <Button variant="ghost" disabled={!rows.length} onClick={exportCsv}><FileDown size={15} />CSV</Button></>} />
      <OfflineNotice />
      {closed.error && <div className="mb-3"><Notice tone="neg">{closed.error}</Notice></div>}
      {accs.online && !closed.loading && !rows.length ? (
        <Card><StateView kind="empty" title={L("No closed trades yet", "هنوز معامله بسته‌شده‌ای نیست")} body={L("Place and close paper orders on the Trading Desk, or record manual trades; analytics appear here.", "در میز معاملات سفارش کاغذی ثبت و بسته کنید یا معامله دستی ثبت کنید؛ تحلیل‌ها اینجا نمایش داده می‌شوند.")} /></Card>
      ) : (
        <>
          {rows.length > 0 && rows.length < 100 && <div className="mb-3"><Notice tone="warn">{L(`Sample size: ${rows.length} trades. Below ~100 trades no metric is statistically meaningful.`, `حجم نمونه: ${rows.length} معامله. زیر حدود ۱۰۰ معامله هیچ شاخصی از نظر آماری معنادار نیست.`)}</Notice></div>}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
            <Stat label={L("Win rate", "نرخ برد")} value={Number.isFinite(m.winRate) ? `${fmtNum(m.winRate, 1)}%` : "—"} />
            <Stat label="Profit Factor" value={fmt(m.pf)} />
            <Stat label="Expectancy" value={fmt(m.expectancy)} />
            <Stat label={L("Net P&L", "سود/زیان خالص")} value={fmt(m.net)} tone={m.net > 0 ? "pos" : m.net < 0 ? "neg" : undefined} />
            <Stat label={L("Max drawdown (realized)", "بیشینه افت (تحقق‌یافته)")} value={fmt(m.maxDd)} tone={m.maxDd > 0 ? "neg" : undefined} />
            <Stat label={L("Trades", "معاملات")} value={String(m.count)} />
          </div>
          {by !== "overall" && (
            <Card className="mt-3" title={by === "symbol" ? L("By symbol", "بر اساس نماد") : L("By account", "بر اساس حساب")} bodyClass="p-0">
              <DataTable caption="Grouped metrics" rowKey={(r) => r.k} rows={groups} columns={[
                { key: "k", header: by === "symbol" ? L("Symbol", "نماد") : L("Account", "حساب"), render: (r) => <b>{r.k}</b> },
                { key: "c", header: L("Trades", "معاملات"), num: true, render: (r) => String(r.count) },
                { key: "w", header: L("Win rate", "نرخ برد"), num: true, render: (r) => `${fmt(r.winRate, 1)}%` },
                { key: "pf", header: "PF", num: true, render: (r) => fmt(r.pf) },
                { key: "net", header: L("Net", "خالص"), num: true, render: (r) => fmt(r.net) }]} />
            </Card>
          )}
          <div className="mt-3 grid gap-3 lg:grid-cols-2">
            <Card title={L("Weekly realized P&L", "سود/زیان تحقق‌یافته هفتگی")}>
              {weekly.length ? <EChart ariaLabel="Weekly realized pnl" height={230} option={(c) => ({ grid: { left: 48, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: weekly.map((w) => w[0]), ...baseAxis(c) }, yAxis: { ...baseAxis(c) },
                series: [{ type: "bar", data: weekly.map(([, v]) => ({ value: +v.toFixed(2), itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } })) }] })} /> : <StateView kind="empty" />}
            </Card>
            <Card title={L("Realized P&L by close hour (UTC, Mon–Fri)", "سود/زیان بر اساس ساعت بستن (UTC، دوشنبه تا جمعه)")}>
              {heat.length ? <EChart ariaLabel="Trading hours heatmap" height={230} option={(c) => ({ grid: { left: 40, right: 10, top: 10, bottom: 40 },
                xAxis: { type: "category", data: Array.from({ length: 24 }, (_, i) => i), ...baseAxis(c) }, yAxis: { type: "category", data: ["Mon", "Tue", "Wed", "Thu", "Fri"], ...baseAxis(c) },
                visualMap: { min: -maxAbs, max: maxAbs, show: false, inRange: { color: [c.neg, c.surface, c.pos] } },
                series: [{ type: "heatmap", data: heat }] })} /> : <StateView kind="empty" />}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
