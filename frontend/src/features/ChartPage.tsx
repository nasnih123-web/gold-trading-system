import { useCallback, useMemo, useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { useI18n } from "@/i18n";
import { Badge, Card, DataTable, Delta, Notice, Segmented, StateView, Tabs } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { useMediaQuery } from "@/hooks/useBackend";
import { useApi } from "@/hooks/useApi";
import { OfflineNotice, ProvenanceBadge, QualityBadge, StalenessBadge, useAccounts, n } from "@/features/common";
import { apiDelete, apiPost, apiPut, type CalendarEventRow, type DatasetRow, type PositionRow, type QuoteRow } from "@/services/api";
import { toast } from "@/design-system/toast";
import { DrawingPanel, DrawingToolbar, type DrawingChange } from "@/features/chart/DrawingPanel";
import { applyClick, DEFAULT_STYLE, drawingSeries, smcSeries, translate, type ClickState, type Drawing, type DrawingKind, type Pt, type SmcResult, type SmcToggle } from "@/features/chart/drawings";

/**
 * Chart of a STORED dataset (CSV import or the declared DEMO set) from the local backend. The data class of the dataset is
 * always shown. No overlays are invented: SMA lines are computed from the plotted candles.
 */
type Kind = "candles" | "line" | "area";
interface CandleOut { t: string; o: string; h: string; l: string; c: string }
interface CandlePage { dataset_id: string; data_class: string; offset: number; candles: CandleOut[] }
const MAX_BARS = 1500;

/** Map calendar events to the first plotted bar at or after the event time (UTC); events outside the range are dropped. */
export function newsMarkers(barTimes: string[], events: CalendarEventRow[]): { x: string; label: string; id: string }[] {
  if (!barTimes.length) return [];
  const ts = barTimes.map((t) => Date.parse(t));
  const out: { x: string; label: string; id: string }[] = [];
  for (const e of events) {
    const et = Date.parse(e.scheduled_at);
    if (et < ts[0] || et > ts[ts.length - 1]) continue;
    const i = ts.findIndex((t) => t >= et);
    if (i >= 0) out.push({ x: barTimes[i].slice(0, 16).replace("T", " "), label: `${e.title}${e.actual ? ` · ${e.actual}` : ""}`, id: e.id });
  }
  return out;
}

function sma(v: number[], k: number) { return v.map((_, i) => (i < k - 1 ? null : +(v.slice(i - k + 1, i + 1).reduce((a, b) => a + b, 0) / k).toFixed(5))); }

export default function ChartPage() {
  const { L, t, fmtNum, fmtDate } = useI18n();
  const [sp, setSp] = useSearchParams();
  const accs = useAccounts();
  const on = accs.online;
  const [kind, setKind] = useState<Kind>("candles");
  const [ov, setOv] = useState({ sma20: true, sma50: true });
  const [bottom, setBottom] = useState("positions");
  const narrow = useMediaQuery("(max-width: 1200px)");
  const datasets = useApi<DatasetRow[]>(on ? "/datasets" : null);
  const quotes = useApi<QuoteRow[]>(on ? "/market/quotes" : null, 8000);
  const dsList = datasets.data ?? [];
  const wantedSymbol = sp.get("symbol");
  const ds = dsList.find((d) => d.id === sp.get("dataset")) ?? (wantedSymbol ? dsList.find((d) => d.symbol === wantedSymbol) : undefined) ?? dsList[0];
  const offset = ds ? Math.max(0, ds.bar_count - MAX_BARS) : 0;
  const page = useApi<CandlePage>(ds ? `/datasets/${ds.id}/candles?offset=${offset}&limit=${MAX_BARS}` : null);
  const data = useMemo(() => (page.data?.candles ?? []).map((k) => ({ t: k.t, o: n(k.o), h: n(k.h), l: n(k.l), c: n(k.c) })), [page.data]);
  const open = useApi<PositionRow[]>(on ? "/execution/positions?status=OPEN" : null, 8000);
  const closed = useApi<PositionRow[]>(on && bottom === "history" ? "/execution/positions?status=CLOSED" : null);
  const symbol = ds?.symbol ?? wantedSymbol ?? "";
  const q = (quotes.data ?? []).find((x) => x.symbol === symbol);
  const [showNews, setShowNews] = useState(true);
  const mk = useApi<{ markers: CalendarEventRow[] }>(on && ds && showNews ? `/news/markers?symbol=${encodeURIComponent(ds.symbol)}&start=${encodeURIComponent(data[0]?.t ?? ds.first_bar)}&end=${encodeURIComponent(data[data.length - 1]?.t ?? ds.last_bar)}&min_impact=HIGH` : null);
  const newsMarks = useMemo(() => newsMarkers(data.map((d) => d.t), mk.data?.markers ?? []), [data, mk.data]);
  // drawings: owned by the user, bound to symbol + timeframe and to an account scope ("" = not tied to an account)
  const [scope, setScope] = useState("");
  const dq = ds ? `/chart/drawings?symbol=${encodeURIComponent(ds.symbol)}&timeframe=${ds.timeframe}${scope ? `&account_id=${scope}` : ""}` : null;
  const drawings = useApi<Drawing[]>(on ? dq : null);
  const drawList = useMemo(() => drawings.data ?? [], [drawings.data]);
  const [click, setClick] = useState<ClickState>({ tool: null, pending: [] });
  const [moving, setMoving] = useState<string | null>(null);
  const fail = useCallback((e: unknown) => toast({ kind: "warn", title: L("Drawing not saved", "ترسیم ذخیره نشد"), body: (e as Error).message }), [L]);
  const change = useCallback(async (d: Drawing, ch: DrawingChange) => {
    try { await apiPut(`/chart/drawings/${d.id}`, { revision: d.revision, ...ch }); } catch (e) { fail(e); } finally { drawings.reload(); }
  }, [drawings, fail]);
  const remove = useCallback(async (d: Drawing) => { try { await apiDelete(`/chart/drawings/${d.id}`); } catch (e) { fail(e); } finally { drawings.reload(); } }, [drawings, fail]);
  const onChartClick = useCallback(async (xi: number, y: number) => {
    if (!ds || xi < 0 || xi >= data.length) return;
    const pt: Pt = { t: data[xi].t, p: +y.toFixed(5) };
    if (moving) {
      const d = drawList.find((x) => x.id === moving);
      setMoving(null);
      if (d) await change(d, { points: translate(d.points, { t: d.points[0]?.t ? pt.t : null, p: d.points[0]?.p != null ? pt.p : null }) });
      return;
    }
    const r = applyClick(click, pt);
    setClick(r.state);
    if (!r.complete || !click.tool) return;
    const text = click.tool === "text" ? (window.prompt?.(L("Annotation text", "متن یادداشت")) ?? "").trim() || L("Note", "یادداشت") : null;
    try {
      await apiPost("/chart/drawings", { symbol: ds.symbol, timeframe: ds.timeframe, kind: click.tool, points: r.complete, style: DEFAULT_STYLE, text, account_id: scope || null });
    } catch (e) { fail(e); } finally { drawings.reload(); }
  }, [ds, data, moving, drawList, click, change, scope, drawings, fail, L]);
  // SMC overlays (heuristic, backend, closed candles only)
  const [smcOn, setSmcOn] = useState<Record<SmcToggle, boolean>>({ structure: false, swings: false, fvg: false, order_blocks: false, equal_levels: false, sweeps: false, premium_discount: false, sessions: false });
  const anySmc = Object.values(smcOn).some(Boolean);
  const smc = useApi<SmcResult>(on && ds && anySmc ? `/chart/smc?dataset_id=${ds.id}&last=${MAX_BARS}` : null);

  const option = useMemo(() => (c: ReturnType<typeof import("@/design-system/chart").chartTheme>) => {
    const x = data.map((d) => d.t.slice(0, 16).replace("T", " "));
    const closes = data.map((d) => d.c);
    const series: object[] = [];
    if (kind === "candles") series.push({ name: symbol, type: "candlestick", data: data.map((d) => [d.o, d.c, d.l, d.h]), itemStyle: { color: c.pos, color0: c.neg, borderColor: c.pos, borderColor0: c.neg } });
    else series.push({ name: symbol, type: "line", data: closes, showSymbol: false, lineStyle: { color: c.gold, width: 2 },
      areaStyle: kind === "area" ? { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: c.gold + "55" }, { offset: 1, color: c.gold + "00" }] } } : undefined });
    if (showNews && newsMarks.length && series[0]) (series[0] as Record<string, unknown>).markLine = { symbol: "none", silent: false, label: { show: true, formatter: "{b}", fontSize: 10, color: c.warn, rotate: 90, position: "insideEndTop" },
      lineStyle: { color: c.warn, type: "dashed", width: 1 }, data: newsMarks.map((m) => ({ name: m.label, xAxis: m.x })) };
    if (ov.sma20) series.push({ name: "SMA 20", type: "line", data: sma(closes, 20), showSymbol: false, lineStyle: { color: c.teal, width: 1.2 } });
    if (ov.sma50) series.push({ name: "SMA 50", type: "line", data: sma(closes, 50), showSymbol: false, lineStyle: { color: c.warn, width: 1.2 } });
    const times = data.map((d) => d.t);
    series.push(...smcSeries(anySmc ? smc.data : null, smcOn, times, x, c), ...drawingSeries(drawList, times, x));
    return {
      animation: false,
      legend: { top: 4, left: 8, textStyle: { color: c.text, fontSize: 11 }, data: [symbol, ...(ov.sma20 ? ["SMA 20"] : []), ...(ov.sma50 ? ["SMA 50"] : [])] },
      tooltip: { trigger: "axis", axisPointer: { type: "cross" } },
      grid: { left: 8, right: 64, top: 30, bottom: 56 },
      xAxis: { type: "category", data: x, ...baseAxis(c), splitLine: { show: false } },
      yAxis: { scale: true, position: "right", ...baseAxis(c) },
      dataZoom: [{ type: "inside", start: 70, end: 100 }, { type: "slider", bottom: 8, height: 22, borderColor: c.grid, textStyle: { color: c.text } }],
      series,
    };
  }, [data, kind, ov, symbol, showNews, newsMarks, drawList, smc.data, smcOn, anySmc]);

  const Toggle = ({ k, label }: { k: keyof typeof ov; label: string }) => (
    <label className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1.5 text-[12.5px] hover:bg-surface-2">
      <span>{label}</span><input type="checkbox" checked={ov[k]} onChange={() => setOv((o) => ({ ...o, [k]: !o[k] }))} className="accent-[var(--gold)]" />
    </label>
  );
  const posCols = [
    { key: "s", header: L("Symbol", "نماد"), render: (r: PositionRow) => r.symbol }, { key: "d", header: L("Side", "جهت"), render: (r: PositionRow) => <Badge tone={r.side === "BUY" ? "pos" : "neg"}>{r.side}</Badge> },
    { key: "v", header: L("Volume", "حجم"), num: true, render: (r: PositionRow) => r.volume }, { key: "e", header: L("Entry", "ورود"), num: true, render: (r: PositionRow) => r.entry_price },
    { key: "sl", header: "SL", num: true, render: (r: PositionRow) => r.stop_loss ?? "—" }, { key: "tp", header: "TP", num: true, render: (r: PositionRow) => r.take_profit ?? "—" },
    { key: "p", header: "P&L", num: true, render: (r: PositionRow) => { const v = n(r.status === "OPEN" ? r.unrealized_pnl : r.realized_pnl); return Number.isFinite(v) ? <Delta v={v} /> : "—"; } },
  ];

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-[20px] font-bold">{t("chart")}</h1>
          {ds && <Badge tone={ds.data_class === "REAL" ? "pos" : "warn"}>{ds.data_class}</Badge>}
          <select aria-label="Dataset" value={ds?.id ?? ""} onChange={(e) => setSp({ dataset: e.target.value })} disabled={!dsList.length} className="h-9 max-w-[420px] rounded-[10px] border border-line bg-surface-2 px-2 text-[13.5px]">
            {!dsList.length && <option value="">{L("No stored datasets", "دیتاستی ذخیره نشده")}</option>}
            {dsList.map((d) => <option key={d.id} value={d.id}>{`[${d.data_class}] ${d.symbol} ${d.timeframe} · ${d.bar_count} bars · ${d.source_label}`}</option>)}
          </select>
          {q && <><span className="num text-[18px] font-semibold">{q.last_price ?? "—"}</span>{q.change_pct != null && <Delta v={n(q.change_pct)} pct />}<ProvenanceBadge p={q.provenance ?? q.data_quality} /><StalenessBadge q={q} /><QualityBadge q={q} /><span className="text-[11.5px] text-fg-3">{q.source ?? q.provider_id}</span></>}
        </div>
        <Segmented label="Chart type" size="sm" value={kind} onChange={setKind} options={[{ value: "candles", label: L("Candles", "کندل") }, { value: "line", label: L("Line", "خطی") }, { value: "area", label: L("Area", "ناحیه‌ای") }]} />
      </div>
      <OfflineNotice />
      {ds && <DrawingToolbar tool={click.tool} pending={click.pending.length} onTool={(k: DrawingKind | null) => { setClick({ tool: k, pending: [] }); setMoving(null); }} />}

      <div className={`grid gap-3 ${narrow ? "grid-cols-1" : "grid-cols-[minmax(0,1fr)_260px]"}`}>
        <div dir="ltr" className="panel relative min-h-[520px] overflow-hidden">
          {on && !datasets.loading && !dsList.length ? (
            <StateView kind="empty" title={L("No market data stored", "داده بازاری ذخیره نشده است")}
              body={L("Import a CSV (or create the declared DEMO dataset) on the Data page; the chart plots stored candles only.", "در صفحه داده یک CSV وارد کنید (یا دیتاست DEMO اعلام‌شده بسازید)؛ نمودار فقط کندل‌های ذخیره‌شده را نشان می‌دهد.")}
              action={<Link to="/data" className="text-gold underline">{L("Open Data", "رفتن به داده")}</Link>} />
          ) : page.loading || datasets.loading ? <StateView kind="loading" /> : page.error ? <div className="p-4"><Notice tone="neg">{page.error}</Notice></div> : data.length ? (
            <>
              {ds && ds.data_class !== "REAL" && <div className="pointer-events-none absolute end-20 top-3 z-10 rounded-md bg-[var(--warn-soft)] px-2 py-0.5 text-[11px] font-bold text-warn">{ds.data_class} DATA</div>}
              <EChart ariaLabel={`${symbol} ${ds?.timeframe ?? ""} price chart (${ds?.data_class ?? ""})`} height={560} option={option} onDataClick={onChartClick} />
            </>
          ) : <StateView kind="empty" />}
        </div>
        <div className="flex flex-col gap-3">
          <Card title={L("Dataset", "دیتاست")}>
            {ds ? (
              <dl className="grid grid-cols-2 gap-y-2 text-[12.5px]">
                <dt className="text-fg-3">{L("Symbol", "نماد")}</dt><dd className="text-end">{ds.symbol}</dd>
                <dt className="text-fg-3">{L("Timeframe", "تایم‌فریم")}</dt><dd className="text-end">{ds.timeframe}</dd>
                <dt className="text-fg-3">{L("Bars", "تعداد کندل")}</dt><dd className="num text-end">{fmtNum(ds.bar_count, 0)}{ds.bar_count > MAX_BARS ? ` (${L("last", "آخرین")} ${MAX_BARS})` : ""}</dd>
                <dt className="text-fg-3">{L("From", "از")}</dt><dd className="num text-end">{fmtDate(ds.first_bar)}</dd>
                <dt className="text-fg-3">{L("To", "تا")}</dt><dd className="num text-end">{fmtDate(ds.last_bar)}</dd>
                <dt className="text-fg-3">{L("Source", "منبع")}</dt><dd className="truncate text-end" title={ds.source_label}>{ds.source_label}</dd>
                <dt className="text-fg-3">{L("Gaps (non-weekend)", "شکاف (غیر آخر هفته)")}</dt><dd className="num text-end">{ds.validation.gaps_other}</dd>
              </dl>
            ) : <p className="text-[12.5px] text-fg-3">{L("No dataset selected.", "دیتاستی انتخاب نشده است.")}</p>}
          </Card>
          <Card title={L("Indicators", "اندیکاتورها")} bodyClass="p-2">
            <Toggle k="sma20" label="SMA 20" /><Toggle k="sma50" label="SMA 50" />
            <label className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1.5 text-[12.5px] hover:bg-surface-2">
              <span>{L("High-impact events", "رویدادهای پراثر")} ({newsMarks.length})</span><input type="checkbox" checked={showNews} onChange={() => setShowNews((v) => !v)} className="accent-[var(--gold)]" />
            </label>
            <p className="px-2 pt-2 text-[11px] text-fg-3">{L("Computed from the plotted candles.", "از کندل‌های نمایش‌داده‌شده محاسبه می‌شود.")}</p>
          </Card>
          <Card title={L("SMC overlays (heuristic)", "تحلیل SMC (اکتشافی)")} bodyClass="p-2">
            {([["structure", "BOS / CHoCH", "BOS / CHoCH"], ["swings", "HH / HL / LH / LL", "HH / HL / LH / LL"], ["fvg", "Fair value gaps", "شکاف ارزش منصفانه (FVG)"], ["order_blocks", "Order blocks", "اوردر بلاک"],
              ["equal_levels", "Equal highs / lows", "سقف/کف‌های برابر"], ["sweeps", "Liquidity sweeps", "جمع‌آوری نقدینگی"], ["premium_discount", "Premium / discount", "پریمیوم / دیسکانت"], ["sessions", "Session high / low (UTC)", "سقف/کف سشن (UTC)"]] as [SmcToggle, string, string][]).map(([k, en, fa]) => (
              <label key={k} className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1.5 text-[12.5px] hover:bg-surface-2">
                <span>{L(en, fa)}</span><input type="checkbox" checked={smcOn[k]} onChange={() => setSmcOn((o) => ({ ...o, [k]: !o[k] }))} className="accent-[var(--gold)]" />
              </label>
            ))}
            {anySmc && smc.data && <p className="px-2 pt-1 text-[11px] text-fg-3">{L("Trend", "روند")}: {smc.data.trend ?? "—"}{smc.data.premium_discount?.current ? ` · ${smc.data.premium_discount.current.zone}` : ""}{smc.data.sessions && !smc.data.sessions.available ? ` · ${L("sessions", "سشن")}: ${smc.data.sessions.reason}` : ""}</p>}
            {anySmc && smc.error && <Notice tone="neg">{smc.error}</Notice>}
            <p className="px-2 pt-2 text-[11px] text-warn">{L("Rule-based labels on closed candles only — analysis, not market truth or a trading signal. Definitions: docs/algorithms/SMC.md.", "برچسب‌های قاعده‌محور فقط روی کندل‌های بسته‌شده — تحلیل است، نه حقیقت بازار یا سیگنال معاملاتی. تعاریف: docs/algorithms/SMC.md.")}</p>
          </Card>
          <Card title={L("Drawings", "ترسیم‌ها")} bodyClass="p-2">
            <select aria-label={L("Drawing scope", "دامنه ترسیم")} value={scope} onChange={(e) => setScope(e.target.value)} className="mb-2 h-8 w-full rounded-[10px] border border-line bg-surface-2 px-2 text-[12px]">
              <option value="">{L("Not tied to an account", "بدون اتصال به حساب")}</option>
              {accs.list.map((a) => <option key={a.id} value={a.id}>{a.alias}</option>)}
            </select>
            {moving && <Notice tone="teal">{L("Click the chart where the first point should go.", "روی نمودار جای نقطه اول را کلیک کنید.")}</Notice>}
            <DrawingPanel drawings={drawList} moving={moving} onChange={change} onDelete={remove} onMove={(d) => setMoving(d?.id ?? null)} />
          </Card>
        </div>
      </div>

      <Card bodyClass="p-0">
        <div className="px-4 pt-1"><Tabs label="Trading panel" value={bottom} onChange={setBottom} tabs={[{ value: "positions", label: L("Open positions", "موقعیت‌های باز") }, { value: "history", label: L("History", "تاریخچه") }]} /></div>
        <DataTable caption={bottom === "positions" ? "Positions" : "History"} dense pageSize={6} rowKey={(r) => r.id} rows={(bottom === "positions" ? open.data : closed.data) ?? []} columns={posCols}
          empty={<StateView kind="empty" body={on ? L("No paper or manual positions.", "موقعیت کاغذی یا دستی وجود ندارد.") : L("Backend offline.", "Backend خاموش است.")} />} />
      </Card>
    </div>
  );
}
