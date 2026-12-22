/**
 * Chart drawing model shared by the chart page, the drawing panel and tests. Drawings are persisted by the backend
 * (/chart/drawings) per user, account, symbol and timeframe; this module only holds pure helpers: how many anchors a
 * tool needs, the click state machine, moving, Fibonacci levels and the ECharts series that render a drawing.
 */
export type DrawingKind = "horizontal_line" | "trend_line" | "vertical_line" | "rectangle" | "ray" | "fib_retracement"
  | "fib_extension" | "text" | "price_label" | "sr_zone";
export interface Pt { t: string | null; p: number | null }
export interface DrawingStyle { color: string; width: number; dash: "solid" | "dashed" | "dotted" }
export interface Drawing { id: string; symbol: string; timeframe: string; kind: DrawingKind; points: Pt[]; style: DrawingStyle; text: string | null;
  visible: boolean; revision: number; account_id: string | null }

/** anchors per tool and which coordinates each anchor keeps (mirrors backend SHAPE). */
export const TOOLS: Record<DrawingKind, { n: number; need: "p" | "t" | "tp"; en: string; fa: string }> = {
  horizontal_line: { n: 1, need: "p", en: "Horizontal line", fa: "خط افقی" },
  trend_line: { n: 2, need: "tp", en: "Trend line", fa: "خط روند" },
  vertical_line: { n: 1, need: "t", en: "Vertical line", fa: "خط عمودی" },
  rectangle: { n: 2, need: "tp", en: "Rectangle", fa: "مستطیل" },
  ray: { n: 2, need: "tp", en: "Ray", fa: "پرتو" },
  fib_retracement: { n: 2, need: "tp", en: "Fib retracement", fa: "فیبوناچی اصلاحی" },
  fib_extension: { n: 3, need: "tp", en: "Fib extension", fa: "فیبوناچی گسترشی" },
  text: { n: 1, need: "tp", en: "Text", fa: "متن" },
  price_label: { n: 1, need: "p", en: "Price label", fa: "برچسب قیمت" },
  sr_zone: { n: 2, need: "p", en: "S/R zone", fa: "ناحیه حمایت/مقاومت" },
};
export const DEFAULT_STYLE: DrawingStyle = { color: "#d4a843", width: 2, dash: "solid" };
export const FIB_RETRACEMENT = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
export const FIB_EXTENSION = [0, 0.618, 1, 1.272, 1.618, 2.618];

/** Keep only the coordinates the tool uses (e.g. a horizontal line stores a price, no time). */
export function shapePoint(kind: DrawingKind, pt: Pt): Pt {
  const need = TOOLS[kind].need;
  return { t: need.includes("t") ? pt.t : null, p: need.includes("p") ? pt.p : null };
}

export interface ClickState { tool: DrawingKind | null; pending: Pt[] }
/** Feed one chart click (in data coordinates). Returns the new state and, once enough anchors exist, the points. */
export function applyClick(s: ClickState, pt: Pt): { state: ClickState; complete: Pt[] | null } {
  if (!s.tool) return { state: s, complete: null };
  const pending = [...s.pending, shapePoint(s.tool, pt)];
  if (pending.length >= TOOLS[s.tool].n) return { state: { tool: s.tool, pending: [] }, complete: pending };
  return { state: { tool: s.tool, pending }, complete: null };
}

/** Move a drawing so that its first anchor lands on `to` (time shift in ms, price shift additive). */
export function translate(points: Pt[], to: Pt): Pt[] {
  const first = points[0];
  if (!first) return points;
  const dt = first.t && to.t ? Date.parse(to.t) - Date.parse(first.t) : 0;
  const dp = first.p != null && to.p != null ? to.p - first.p : 0;
  return points.map((q) => ({ t: q.t ? new Date(Date.parse(q.t) + dt).toISOString() : null, p: q.p != null ? +(q.p + dp).toFixed(6) : null }));
}

export function fibLevels(kind: "fib_retracement" | "fib_extension", pts: Pt[]): { ratio: number; price: number }[] {
  const [a, b, c] = pts.map((q) => q.p ?? NaN);
  if (kind === "fib_retracement") return FIB_RETRACEMENT.map((r) => ({ ratio: r, price: +(b - (b - a) * r).toFixed(6) }));
  return FIB_EXTENSION.map((r) => ({ ratio: r, price: +(c + (b - a) * r).toFixed(6) }));
}

/** Index of the first bar at or after time t (snapping a drawing anchor to the plotted bars); -1 when after the last bar. */
export function barIndex(barTimes: number[], t: string | null): number {
  if (!t || !barTimes.length) return -1;
  const x = Date.parse(t);
  let lo = 0, hi = barTimes.length - 1;
  if (x > barTimes[hi]) return -1;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (barTimes[mid] < x) lo = mid + 1; else hi = mid; }
  return lo;
}

type Series = Record<string, unknown>;
/** ECharts series for the visible drawings on a category x-axis whose labels are `cats` (one per bar). */
export function drawingSeries(drawings: Drawing[], barTimesIso: string[], cats: string[]): Series[] {
  const times = barTimesIso.map((t) => Date.parse(t));
  const out: Series[] = [];
  const last = cats.length - 1;
  for (const d of drawings) {
    if (!d.visible) continue;
    const ls = { color: d.style.color, width: d.style.width, type: d.style.dash };
    const idx = d.points.map((q) => barIndex(times, q.t));
    const xy = (i: number) => [cats[idx[i]], d.points[i].p];
    const base = { id: `drawing-${d.id}`, name: TOOLS[d.kind].en, type: "line", silent: true, showSymbol: true, symbolSize: 5, lineStyle: ls, itemStyle: { color: d.style.color }, z: 5 };
    const tooltipOff = { tooltip: { show: false } };
    if (d.kind === "horizontal_line" || d.kind === "price_label") {
      out.push({ ...base, ...tooltipOff, data: [], markLine: { symbol: "none", silent: true, lineStyle: ls,
        label: { show: true, position: d.kind === "price_label" ? "end" : "insideEndTop", formatter: d.kind === "price_label" ? `${d.points[0].p}` : (d.text ?? `${d.points[0].p}`), color: d.style.color },
        data: [{ yAxis: d.points[0].p }] } });
    } else if (d.kind === "vertical_line") {
      if (idx[0] < 0) continue;
      out.push({ ...base, ...tooltipOff, data: [], markLine: { symbol: "none", silent: true, lineStyle: ls, label: { show: !!d.text, formatter: d.text ?? "" }, data: [{ xAxis: cats[idx[0]] }] } });
    } else if (d.kind === "trend_line" || d.kind === "ray") {
      if (idx.some((i) => i < 0)) continue;
      const pts = [xy(0), xy(1)];
      if (d.kind === "ray" && idx[1] !== idx[0] && idx[1] < last) {
        const slope = ((d.points[1].p ?? 0) - (d.points[0].p ?? 0)) / (idx[1] - idx[0]);
        pts.push([cats[last], +((d.points[1].p ?? 0) + slope * (last - idx[1])).toFixed(6)]);
      }
      out.push({ ...base, data: pts });
    } else if (d.kind === "rectangle") {
      if (idx.some((i) => i < 0)) continue;
      out.push({ ...base, ...tooltipOff, data: [], markArea: { silent: true, itemStyle: { color: d.style.color + "22", borderColor: d.style.color, borderWidth: d.style.width, borderType: d.style.dash },
        data: [[{ xAxis: cats[idx[0]], yAxis: d.points[0].p }, { xAxis: cats[idx[1]], yAxis: d.points[1].p }]] } });
    } else if (d.kind === "sr_zone") {
      out.push({ ...base, ...tooltipOff, data: [], markArea: { silent: true, label: { show: true, formatter: d.text ?? "S/R", position: "insideTopLeft", color: d.style.color },
        itemStyle: { color: d.style.color + "26", borderColor: d.style.color, borderWidth: 1, borderType: d.style.dash }, data: [[{ yAxis: d.points[0].p }, { yAxis: d.points[1].p }]] } });
    } else if (d.kind === "fib_retracement" || d.kind === "fib_extension") {
      if (idx.some((i) => i < 0)) continue;
      const from = cats[Math.min(...idx)];
      out.push({ ...base, data: d.points.map((_, i) => xy(i)), lineStyle: { ...ls, type: "dotted", width: 1 },
        markLine: { symbol: "none", silent: true, lineStyle: ls, label: { show: true, position: "insideEndTop", color: d.style.color, fontSize: 10 },
          data: fibLevels(d.kind, d.points).map((l) => [{ coord: [from, l.price], name: `${(l.ratio * 100).toFixed(1)}% · ${l.price}` }, { coord: [cats[last], l.price] }]) } });
    } else if (d.kind === "text") {
      if (idx[0] < 0) continue;
      out.push({ ...base, type: "scatter", symbolSize: 1, data: [xy(0)], label: { show: true, formatter: d.text ?? "", color: d.style.color, fontSize: 12 + d.style.width, position: "top" } });
    }
  }
  return out;
}

// ---------------------------------------------------------------------------------------------- SMC overlays
export interface SmcEvent { kind: string; direction: string | null; index: number; time: string; confirmed_index: number; confirmed_at: string;
  price?: number; level?: number; top?: number; bottom?: number; label?: string | null; session?: string; high?: number; low?: number;
  state: { status?: string } ; provisional?: boolean }
export interface SmcResult { heuristic: boolean; disclaimer: string; timeframe: string; bars_used: number; data_class: string; trend?: string;
  structure?: SmcEvent[]; fvg?: SmcEvent[]; order_blocks?: SmcEvent[]; equal_levels?: SmcEvent[]; sweeps?: SmcEvent[];
  premium_discount?: { current: { high: number; low: number; equilibrium: number; zone: string; close: number } | null };
  sessions?: { available: boolean; reason: string | null; sessions: SmcEvent[] } }
export type SmcToggle = "structure" | "swings" | "fvg" | "order_blocks" | "equal_levels" | "sweeps" | "premium_discount" | "sessions";
export interface SmcColors { pos: string; neg: string; warn: string; teal: string; gold: string }

/** Overlay series for the SMC result. Events are placed by TIME on the plotted bars (indices differ when the chart
 * shows a different window); events outside the plotted range are dropped. Filled / invalidated zones end where
 * they were filled; active zones extend to the last bar. */
export function smcSeries(r: SmcResult | null, on: Record<SmcToggle, boolean>, barTimesIso: string[], cats: string[], c: SmcColors): Series[] {
  if (!r || !cats.length) return [];
  const times = barTimesIso.map((t) => Date.parse(t));
  const at = (t: string | null | undefined) => barIndex(times, t ?? null);
  const last = cats.length - 1;
  const out: Series[] = [];
  const zones = (list: SmcEvent[] | undefined, name: string, alpha: string) => {
    const data: object[] = [];
    for (const e of list ?? []) {
      const i = at(e.time);
      if (i < 0 || e.top == null || e.bottom == null) continue;
      const st = e.state as Record<string, string | null>;
      const endT = st.filled_at ?? st.invalidated_at;
      const j = endT ? at(endT) : last;
      const col = e.direction === "bullish" ? c.pos : c.neg;
      data.push([{ xAxis: cats[i], yAxis: e.bottom, itemStyle: { color: col + alpha, borderColor: col, borderWidth: 0.5, borderType: st.status === "ACTIVE" || st.status === "UNFILLED" ? "solid" : "dashed" },
        name: `${name} ${e.direction} · ${st.status ?? ""}${e.provisional ? " · provisional" : ""}` }, { xAxis: cats[j < 0 ? last : j], yAxis: e.top }]);
    }
    if (data.length) out.push({ id: `smc-${name}`, name, type: "line", data: [], silent: true, markArea: { silent: true, label: { show: false }, data } });
  };
  if (on.fvg) zones(r.fvg, "FVG", "2a");
  if (on.order_blocks) zones(r.order_blocks, "OB", "40");
  if (on.structure && r.structure) {
    const data: object[] = [];
    for (const e of r.structure) {
      if (e.kind !== "bos" && e.kind !== "choch") continue;
      const i = at(e.time), j = at(e.confirmed_at);
      if (i < 0 || j < 0) continue;
      const col = e.direction === "bullish" ? c.pos : c.neg;
      data.push([{ coord: [cats[i], e.level], name: e.kind.toUpperCase(), lineStyle: { color: col, type: e.kind === "choch" ? "dashed" : "solid", width: 1.2 } }, { coord: [cats[j], e.level] }]);
    }
    if (data.length) out.push({ id: "smc-structure", name: "BOS/CHoCH", type: "line", data: [], silent: true,
      markLine: { symbol: "none", silent: true, label: { show: true, position: "middle", fontSize: 9, formatter: "{b}" }, data } });
  }
  if (on.swings && r.structure) {
    const pts = r.structure.filter((e) => e.kind.startsWith("swing") && e.label && at(e.time) >= 0)
      .map((e) => ({ value: [cats[at(e.time)], e.price], label: { formatter: e.label, position: e.kind === "swing_high" ? "top" : "bottom" } }));
    if (pts.length) out.push({ id: "smc-swings", name: "HH/HL/LH/LL", type: "scatter", symbolSize: 4, itemStyle: { color: c.teal }, label: { show: true, fontSize: 9, color: c.teal }, data: pts });
  }
  if (on.equal_levels && r.equal_levels) {
    const data = r.equal_levels.filter((e) => at(e.time) >= 0).map((e) => [{ coord: [cats[at(e.time)], e.level], name: e.kind === "equal_highs" ? "EQH" : "EQL" }, { coord: [cats[last], e.level] }]);
    if (data.length) out.push({ id: "smc-eq", name: "EQH/EQL", type: "line", data: [], silent: true, markLine: { symbol: "none", silent: true, lineStyle: { color: c.warn, type: "dotted" }, label: { show: true, fontSize: 9, formatter: "{b}" }, data } });
  }
  if (on.sweeps && r.sweeps) {
    const pts = r.sweeps.filter((e) => at(e.confirmed_at) >= 0).map((e) => ({ value: [cats[at(e.confirmed_at)], e.level], itemStyle: { color: e.direction === "bullish" ? c.pos : c.neg } }));
    if (pts.length) out.push({ id: "smc-sweeps", name: "Liquidity sweep", type: "scatter", symbol: "diamond", symbolSize: 8, data: pts });
  }
  if (on.premium_discount && r.premium_discount?.current) {
    const pd = r.premium_discount.current;
    out.push({ id: "smc-pd", name: "Premium/Discount", type: "line", data: [], silent: true, markArea: { silent: true, data: [
      [{ yAxis: pd.equilibrium, itemStyle: { color: c.neg + "12" }, name: "Premium" }, { yAxis: pd.high }],
      [{ yAxis: pd.low, itemStyle: { color: c.pos + "12" }, name: "Discount" }, { yAxis: pd.equilibrium }]] },
      markLine: { symbol: "none", silent: true, lineStyle: { color: c.gold, type: "dashed" }, label: { formatter: "EQ" }, data: [{ yAxis: pd.equilibrium }] } });
  }
  if (on.sessions && r.sessions?.available) {
    const data: object[] = [];
    for (const s of r.sessions.sessions) {
      const i = at(s.time), j = at(s.confirmed_at);
      if (i < 0 || j < 0) continue;
      data.push([{ coord: [cats[i], s.high], name: `${s.session} H` }, { coord: [cats[j], s.high] }], [{ coord: [cats[i], s.low], name: `${s.session} L` }, { coord: [cats[j], s.low] }]);
    }
    if (data.length) out.push({ id: "smc-sessions", name: "Sessions", type: "line", data: [], silent: true, markLine: { symbol: "none", silent: true, lineStyle: { color: c.teal, width: 1, type: "dashed" }, label: { show: true, fontSize: 9, formatter: "{b}" }, data } });
  }
  return out;
}
