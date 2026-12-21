import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Crosshair, Minus, PenLine, Ruler, Square, Type, TrendingUp, Layers, Newspaper, Grid2x2, Maximize2, Eye } from "lucide-react";
import { GlassToolbar, GlassToolbarButton, GlassToolbarGroup, GlassToolbarSpacer } from "@glass-hq/liquid-glass";
import { useI18n } from "@/i18n";
import { Badge, Card, DataTable, Delta, DemoBadge, Segmented, Tabs } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { Glass, useGlass } from "@/design-system/glass";
import { toast } from "@/design-system/toast";
import { candles, calendar, instruments, positions, quote, trades } from "@/mocks/data";
import { useTick, useMediaQuery } from "@/hooks/useBackend";

const TFS = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] as const;
const TF_MIN: Record<string, number> = { M1: 1, M5: 5, M15: 15, M30: 30, H1: 60, H4: 240, D1: 1440, W1: 10080 };
type Kind = "candles" | "line" | "area";

function sma(v: number[], n: number) { return v.map((_, i) => (i < n - 1 ? null : +(v.slice(i - n + 1, i + 1).reduce((a, b) => a + b, 0) / n).toFixed(2))); }

function ChartToolbar({ onTool }: { onTool: (name: string) => void }) {
  const { engine } = useGlass();
  const tools: [string, React.ReactNode][] = [["Crosshair", <Crosshair size={16} />], ["Trendline", <TrendingUp size={16} />], ["Horizontal", <Minus size={16} />],
    ["Fibonacci", <Ruler size={16} />], ["Zone (S/D, OB, FVG)", <Square size={16} />], ["Brush", <PenLine size={16} />], ["Text", <Type size={16} />]];
  if (engine === "active") {
    return (
      <GlassToolbar aria-label="Drawing tools" orientation="vertical">
        <GlassToolbarGroup>{tools.map(([n, ic]) => <GlassToolbarButton key={n} aria-label={n} title={n} onClick={() => onTool(n)}>{ic}</GlassToolbarButton>)}</GlassToolbarGroup>
        <GlassToolbarSpacer />
        <GlassToolbarGroup><GlassToolbarButton aria-label="Toggle visibility" onClick={() => onTool("Visibility")}><Eye size={16} /></GlassToolbarButton></GlassToolbarGroup>
      </GlassToolbar>
    );
  }
  return (
    <Glass radius={16} className="flex flex-col gap-0.5 p-1" role="toolbar" aria-label="Drawing tools">
      {tools.map(([n, ic]) => <button key={n} type="button" aria-label={n} title={n} onClick={() => onTool(n)} className="flex h-8 w-8 items-center justify-center rounded-[10px] text-fg-2 hover:bg-surface-2 hover:text-fg">{ic}</button>)}
    </Glass>
  );
}

export default function ChartPage() {
  const { L, t, fmtNum, fmtDate, lang } = useI18n();
  const [sp, setSp] = useSearchParams();
  const symbol = sp.get("symbol") ?? "XAUUSD";
  const [tf, setTf] = useState<(typeof TFS)[number]>("H1");
  const [kind, setKind] = useState<Kind>("candles");
  const [overlays, setOverlays] = useState({ sma20: true, sma50: true, sr: true, fvg: true, ob: true, bos: true, signals: true, history: true, news: true });
  const [multi, setMulti] = useState(false);
  const [bottom, setBottom] = useState("positions");
  const tick = useTick(3000);
  const narrow = useMediaQuery("(max-width: 1200px)");
  const ins = instruments.find((i) => i.symbol === symbol) ?? instruments[0];
  const data = useMemo(() => candles(ins.symbol, 220, TF_MIN[tf]), [ins.symbol, tf]);
  const q = quote(ins, tick);
  const onTool = (n: string) => toast({ kind: "info", title: `${n}`, body: L("Interactive drawing persistence arrives with the chart engine in Phase 1. Overlays shown are computed from DEMO candles.", "ذخیره ترسیم تعاملی با موتور نمودار در فاز یک می‌آید. لایه‌های نمایش‌داده‌شده از کندل‌های نمایشی محاسبه شده‌اند.") });

  const option = useMemo(() => (c: ReturnType<typeof import("@/design-system/chart").chartTheme>) => {
    const x = data.map((d) => new Date(d.t).toISOString().slice(5, 16).replace("T", " "));
    const closes = data.map((d) => d.c);
    const hi = Math.max(...data.slice(-80).map((d) => d.h)), lo = Math.min(...data.slice(-80).map((d) => d.l));
    const series: object[] = [];
    if (kind === "candles") series.push({ name: ins.symbol, type: "candlestick", data: data.map((d) => [d.o, d.c, d.l, d.h]),
      itemStyle: { color: c.pos, color0: c.neg, borderColor: c.pos, borderColor0: c.neg },
      markLine: overlays.sr ? { symbol: "none", label: { color: c.text, fontSize: 10, formatter: "{b}" }, lineStyle: { type: "dashed" },
        data: [{ name: "R", yAxis: +hi.toFixed(2), lineStyle: { color: c.neg } }, { name: "S", yAxis: +lo.toFixed(2), lineStyle: { color: c.pos } }] } : undefined,
      markArea: (overlays.fvg || overlays.ob) ? { silent: true, data: [
        ...(overlays.fvg ? [[{ name: "FVG", xAxis: x[150], yAxis: data[150].h, itemStyle: { color: c.teal + "22", borderColor: c.teal + "88", borderWidth: 1 }, label: { color: c.teal, fontSize: 10 } }, { xAxis: x[175], yAxis: data[152].l }]] : []),
        ...(overlays.ob ? [[{ name: "OB", xAxis: x[110], yAxis: data[110].h, itemStyle: { color: c.gold + "1f", borderColor: c.gold + "88", borderWidth: 1 }, label: { color: c.gold, fontSize: 10 } }, { xAxis: x[135], yAxis: data[110].l }]] : []),
      ] } : undefined,
      markPoint: (overlays.bos || overlays.signals || overlays.history) ? { symbolSize: 36, label: { fontSize: 9, color: "#fff" }, data: [
        ...(overlays.bos ? [{ name: "BOS", value: "BOS", coord: [x[160], data[160].h], itemStyle: { color: c.teal } }, { name: "CHoCH", value: "CHoCH", coord: [x[95], data[95].l], symbolRotate: 180, itemStyle: { color: c.warn } }] : []),
        ...(overlays.signals ? [{ name: "Signal", value: "BUY", coord: [x[205], data[205].l], symbolRotate: 180, itemStyle: { color: c.pos } }] : []),
        ...(overlays.history ? [{ name: "Exit", value: "TP", coord: [x[185], data[185].h], itemStyle: { color: c.gold } }] : []),
      ] } : undefined });
    else series.push({ name: ins.symbol, type: "line", data: closes, showSymbol: false, lineStyle: { color: c.gold, width: 2 },
      areaStyle: kind === "area" ? { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: c.gold + "55" }, { offset: 1, color: c.gold + "00" }] } } : undefined });
    if (overlays.sma20) series.push({ name: "SMA 20", type: "line", data: sma(closes, 20), showSymbol: false, lineStyle: { color: c.teal, width: 1.2 } });
    if (overlays.sma50) series.push({ name: "SMA 50", type: "line", data: sma(closes, 50), showSymbol: false, lineStyle: { color: c.warn, width: 1.2 } });
    series.push({ name: "Volume", type: "bar", xAxisIndex: 1, yAxisIndex: 1, data: data.map((d) => ({ value: d.v, itemStyle: { color: (d.c >= d.o ? c.pos : c.neg) + "66" } })) });
    if (overlays.news) series.push({ name: "News", type: "scatter", data: [[x[120], lo], [x[190], lo]], symbol: "pin", symbolSize: 22, itemStyle: { color: c.warn } });
    return {
      animation: false,
      legend: { top: 4, left: 8, textStyle: { color: c.text, fontSize: 11 }, data: [ins.symbol, "SMA 20", "SMA 50"].filter((n) => n === ins.symbol || (n === "SMA 20" ? overlays.sma20 : overlays.sma50)) },
      tooltip: { trigger: "axis", axisPointer: { type: "cross" } },
      axisPointer: { link: [{ xAxisIndex: "all" }] },
      grid: [{ left: 8, right: 64, top: 30, bottom: 110 }, { left: 8, right: 64, height: 52, bottom: 46 }],
      xAxis: [{ type: "category", data: x, ...baseAxis(c), splitLine: { show: false } }, { type: "category", gridIndex: 1, data: x, show: false }],
      yAxis: [{ scale: true, position: "right", ...baseAxis(c) }, { gridIndex: 1, show: false }],
      dataZoom: [{ type: "inside", xAxisIndex: [0, 1], start: 55, end: 100 }, { type: "slider", xAxisIndex: [0, 1], bottom: 8, height: 22, borderColor: c.grid, textStyle: { color: c.text } }],
      series,
    };
  }, [data, kind, overlays, ins.symbol]);

  const Toggle = ({ k, label }: { k: keyof typeof overlays; label: string }) => (
    <label className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1.5 text-[12.5px] hover:bg-surface-2">
      <span>{label}</span><input type="checkbox" checked={overlays[k]} onChange={() => setOverlays((o) => ({ ...o, [k]: !o[k] }))} className="accent-[var(--gold)]" />
    </label>
  );

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-[20px] font-bold">{t("chart")}</h1><DemoBadge />
          <select aria-label="Symbol" value={ins.symbol} onChange={(e) => setSp({ symbol: e.target.value })} className="h-9 rounded-[10px] border border-line bg-surface-2 px-2 text-[13.5px]">
            {instruments.map((i) => <option key={i.symbol} value={i.symbol}>{i.symbol}</option>)}
          </select>
          <span className="num text-[18px] font-semibold">{fmtNum(q.last, ins.digits)}</span><Delta v={q.chgPct} pct />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Segmented label="Timeframe" size="sm" value={tf} onChange={setTf} options={TFS.map((x) => ({ value: x, label: x }))} />
          <Segmented label="Chart type" size="sm" value={kind} onChange={setKind} options={[{ value: "candles", label: L("Candles", "کندل") }, { value: "line", label: L("Line", "خطی") }, { value: "area", label: L("Area", "ناحیه‌ای") }]} />
          <button type="button" aria-pressed={multi} onClick={() => setMulti((m) => !m)} className={`flex h-8 items-center gap-1.5 rounded-[10px] border px-2.5 text-[12px] ${multi ? "border-gold text-gold" : "border-line text-fg-2"}`}><Grid2x2 size={14} />{L("Multi-chart", "چند نمودار")}</button>
        </div>
      </div>

      <div className={`grid gap-3 ${narrow ? "grid-cols-1" : "grid-cols-[220px_minmax(0,1fr)_260px]"}`}>
        {!narrow && (
          <Card title={L("Watchlist", "دیده‌بان")} demo bodyClass="p-1.5">
            {instruments.map((i) => { const qq = quote(i, tick); return (
              <button key={i.symbol} onClick={() => setSp({ symbol: i.symbol })} className={`flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-start text-[12.5px] ${i.symbol === ins.symbol ? "bg-[var(--gold-soft)]" : "hover:bg-surface-2"}`}>
                <span className="font-semibold">{i.symbol}</span><span className="text-end"><span className="num block">{fmtNum(qq.last, i.digits)}</span><Delta v={qq.chgPct} pct /></span>
              </button>); })}
          </Card>
        )}
        <div dir="ltr" className="panel relative min-h-[520px] overflow-hidden">
          <div className="absolute start-2 top-12 z-10"><ChartToolbar onTool={onTool} /></div>
          <div className="pointer-events-none absolute end-20 top-3 z-10 rounded-md bg-[var(--warn-soft)] px-2 py-0.5 text-[11px] font-bold text-warn">DEMO DATA</div>
          {multi ? (
            <div className="grid h-full grid-cols-1 md:grid-cols-2">
              {(["M15", "H1", "H4", "D1"] as const).map((x) => (
                <div key={x} className="border-line/60 p-1 [&:nth-child(odd)]:md:border-e [&:nth-child(-n+2)]:border-b">
                  <div className="ps-10 text-[11px] text-fg-3">{ins.symbol} · {x}</div>
                  <EChart ariaLabel={`${ins.symbol} ${x} (demo)`} height={240} option={(c) => { const d = candles(ins.symbol, 120, TF_MIN[x]); return {
                    animation: false, grid: { left: 8, right: 52, top: 8, bottom: 20 }, xAxis: { type: "category", data: d.map((k) => k.t), show: false },
                    yAxis: { scale: true, position: "right", ...baseAxis(c) }, series: [{ type: "candlestick", data: d.map((k) => [k.o, k.c, k.l, k.h]), itemStyle: { color: c.pos, color0: c.neg, borderColor: c.pos, borderColor0: c.neg } }] }; }} />
                </div>
              ))}
            </div>
          ) : <div className="ps-12"><EChart ariaLabel={`${ins.symbol} ${tf} price chart (demo data)`} height={560} option={option} /></div>}
        </div>
        <div className="flex flex-col gap-3">
          <Card title={L("Market details", "مشخصات بازار")} demo>
            <dl className="grid grid-cols-2 gap-y-2 text-[12.5px]">
              <dt className="text-fg-3">{L("Name", "نام")}</dt><dd className="text-end">{lang === "fa" ? ins.fa : ins.en}</dd>
              <dt className="text-fg-3">Bid / Ask</dt><dd className="num text-end">{fmtNum(q.bid, ins.digits)} / {fmtNum(q.ask, ins.digits)}</dd>
              <dt className="text-fg-3">{L("Spread", "اسپرد")}</dt><dd className="num text-end">{fmtNum(q.spread, ins.digits)}</dd>
              <dt className="text-fg-3">{L("Contract size", "اندازه قرارداد")}</dt><dd className="text-end text-fg-3">{L("unknown", "نامشخص")}</dd>
              <dt className="text-fg-3">{L("Tick size", "حداقل تغییر")}</dt><dd className="text-end text-fg-3">{L("unknown", "نامشخص")}</dd>
              <dt className="text-fg-3">{L("Session", "جلسه")}</dt><dd className="text-end">London</dd>
            </dl>
          </Card>
          <Card title={L("Indicators & overlays", "اندیکاتور و لایه‌ها")} bodyClass="p-2">
            <Toggle k="sma20" label="SMA 20" /><Toggle k="sma50" label="SMA 50" /><Toggle k="sr" label={L("Support & Resistance", "حمایت و مقاومت")} />
            <Toggle k="ob" label="Order Block" /><Toggle k="fvg" label="Fair Value Gap" /><Toggle k="bos" label="BOS / CHoCH" />
            <Toggle k="signals" label={L("Signals", "سیگنال‌ها")} /><Toggle k="history" label={L("Past entries/exits", "ورود/خروج گذشته")} /><Toggle k="news" label={L("News events", "رویدادهای خبری")} />
            <p className="px-2 pt-2 text-[11px] text-fg-3"><Layers size={11} className="inline" /> {L("Zones are illustrative placements on DEMO data, not detector output.", "نواحی جای‌گذاری نمایشی روی داده دمو هستند، نه خروجی الگوریتم تشخیص.")}</p>
          </Card>
          <Card title={L("Upcoming events", "رویدادهای پیش‌رو")} demo bodyClass="p-2">
            {calendar.slice(0, 3).map((e) => <div key={e.id} className="flex items-center justify-between px-2 py-1 text-[12px]"><span className="flex items-center gap-1.5"><Newspaper size={12} className="text-warn" />{e.event}</span><span className="num text-fg-3">{fmtDate(e.at, false)}</span></div>)}
          </Card>
        </div>
      </div>

      <Card bodyClass="p-0">
        <div className="flex items-center justify-between px-4 pt-1">
          <Tabs label="Trading panel" value={bottom} onChange={setBottom} tabs={[{ value: "positions", label: L("Positions", "موقعیت‌ها") }, { value: "history", label: L("History", "تاریخچه") }]} />
          <Maximize2 size={14} className="text-fg-3" aria-hidden />
        </div>
        {bottom === "positions" ? (
          <DataTable caption="Positions" dense rowKey={(r) => r.id} rows={positions} columns={[
            { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
            { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => fmtNum(r.entry) }, { key: "sl", header: "SL", num: true, render: (r) => fmtNum(r.sl) },
            { key: "tp", header: "TP", num: true, render: (r) => fmtNum(r.tp) }, { key: "p", header: "P&L", num: true, render: (r) => <Delta v={r.pnl} /> }]} />
        ) : (
          <DataTable caption="History" dense pageSize={6} rowKey={(r) => r.id} rows={trades} columns={[
            { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
            { key: "c", header: L("Closed", "بسته شده"), render: (r) => <span className="num">{fmtDate(r.closed)}</span> }, { key: "p", header: "P&L", num: true, render: (r) => <Delta v={r.pnl} /> }]} />
        )}
      </Card>
    </div>
  );
}
