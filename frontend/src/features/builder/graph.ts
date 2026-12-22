/**
 * Flow-canvas graph model (client side). The backend compiler (/strategy-builder/graphs/compile) is the authority;
 * these helpers give immediate feedback while editing: typed ports, one connection per single input, no cycles.
 */
export type PortType = "numeric" | "bool";
export type OutType = "series" | "number" | "bool" | null;
export interface ParamField { key: string; kind: "number" | "select"; options?: string[]; min?: number; max?: number; step?: number }
export interface NodeDef { type: string; en: string; fa: string; color: string; inputs: { port: string; type: PortType; many?: boolean }[]; output: OutType;
  defaults: Record<string, string | number>; fields: ParamField[] }
export interface GNode { id: string; type: string; params: Record<string, string | number>; position: { x: number; y: number } }
export interface GEdge { source: string; source_port: "out"; target: string; target_port: string }
export interface Graph { schema_version: 1; nodes: GNode[]; edges: GEdge[] }

const SRC = ["close", "open", "high", "low"];
export const NODE_DEFS: NodeDef[] = [
  { type: "price", en: "Price input", fa: "ورودی قیمت", color: "var(--gold)", inputs: [], output: "series", defaults: { source: "close" }, fields: [{ key: "source", kind: "select", options: SRC }] },
  { type: "indicator", en: "Indicator", fa: "اندیکاتور", color: "var(--teal)", inputs: [], output: "series", defaults: { indicator: "ema", period: 20, source: "close" },
    fields: [{ key: "indicator", kind: "select", options: ["sma", "ema", "rsi", "atr", "highest", "lowest"] }, { key: "period", kind: "number", min: 1, max: 1000, step: 1 }, { key: "source", kind: "select", options: SRC }] },
  { type: "constant", en: "Constant", fa: "مقدار ثابت", color: "var(--text-2)", inputs: [], output: "number", defaults: { value: 50 }, fields: [{ key: "value", kind: "number", step: 0.01 }] },
  { type: "comparison", en: "Comparison", fa: "مقایسه", color: "var(--warn)", inputs: [{ port: "a", type: "numeric" }, { port: "b", type: "numeric" }], output: "bool", defaults: { op: "gt" }, fields: [{ key: "op", kind: "select", options: ["gt", "lt"] }] },
  { type: "cross", en: "Cross above / below", fa: "تقاطع بالا/پایین", color: "var(--warn)", inputs: [{ port: "a", type: "numeric" }, { port: "b", type: "numeric" }], output: "bool", defaults: { direction: "above" }, fields: [{ key: "direction", kind: "select", options: ["above", "below"] }] },
  { type: "and", en: "AND", fa: "و (AND)", color: "var(--text-2)", inputs: [{ port: "in", type: "bool", many: true }], output: "bool", defaults: {}, fields: [] },
  { type: "or", en: "OR", fa: "یا (OR)", color: "var(--text-2)", inputs: [{ port: "in", type: "bool", many: true }], output: "bool", defaults: {}, fields: [] },
  { type: "entry", en: "Entry condition", fa: "شرط ورود", color: "var(--pos)", inputs: [{ port: "condition", type: "bool" }], output: null, defaults: { side: "long" }, fields: [{ key: "side", kind: "select", options: ["long", "short"] }] },
  { type: "exit", en: "Exit condition", fa: "شرط خروج", color: "var(--neg)", inputs: [{ port: "condition", type: "bool" }], output: null, defaults: { side: "long" }, fields: [{ key: "side", kind: "select", options: ["long", "short", "both"] }] },
  { type: "stop_loss", en: "Stop loss", fa: "حد ضرر", color: "var(--neg)", inputs: [], output: null, defaults: { type: "atr", value: 2, period: 14 },
    fields: [{ key: "type", kind: "select", options: ["atr", "percent", "points"] }, { key: "value", kind: "number", min: 0, step: 0.1 }, { key: "period", kind: "number", min: 1, max: 500, step: 1 }] },
  { type: "take_profit", en: "Take profit", fa: "حد سود", color: "var(--pos)", inputs: [], output: null, defaults: { type: "r_multiple", value: 2 },
    fields: [{ key: "type", kind: "select", options: ["r_multiple", "percent", "points"] }, { key: "value", kind: "number", min: 0, step: 0.1 }] },
  { type: "trailing_stop", en: "Trailing stop", fa: "حد ضرر متحرک", color: "var(--neg)", inputs: [], output: null, defaults: { type: "atr", value: 3, period: 14 },
    fields: [{ key: "type", kind: "select", options: ["atr", "percent", "points"] }, { key: "value", kind: "number", min: 0, step: 0.1 }, { key: "period", kind: "number", min: 1, max: 500, step: 1 }] },
  { type: "time_exit", en: "Time exit", fa: "خروج زمانی", color: "var(--neg)", inputs: [], output: null, defaults: { bars: 48 }, fields: [{ key: "bars", kind: "number", min: 1, step: 1 }] },
  { type: "position_sizing", en: "Position sizing", fa: "اندازه موقعیت", color: "var(--gold)", inputs: [], output: null, defaults: { mode: "risk_policy" }, fields: [{ key: "mode", kind: "select", options: ["risk_policy"] }] },
  { type: "risk_constraints", en: "Risk constraints", fa: "محدودیت ریسک", color: "var(--gold)", inputs: [], output: null, defaults: { max_risk_per_trade_pct: 0.5 },
    fields: [{ key: "max_risk_per_trade_pct", kind: "number", min: 0, max: 100, step: 0.05 }, { key: "max_open_positions", kind: "number", min: 1, step: 1 }] },
];
export const DEF: Record<string, NodeDef> = Object.fromEntries(NODE_DEFS.map((d) => [d.type, d]));

export function emptyGraph(): Graph { return { schema_version: 1, nodes: [], edges: [] }; }

export function addNode(g: Graph, type: string, id: string, position = { x: 40, y: 40 }): Graph {
  const d = DEF[type];
  if (!d) throw new Error(`unknown node type ${type}`);
  return { ...g, nodes: [...g.nodes, { id, type, params: { ...d.defaults }, position }] };
}
export function removeNode(g: Graph, id: string): Graph {
  return { ...g, nodes: g.nodes.filter((n) => n.id !== id), edges: g.edges.filter((e) => e.source !== id && e.target !== id) };
}
export function setParam(g: Graph, id: string, key: string, value: string | number | null): Graph {
  return { ...g, nodes: g.nodes.map((n) => {
    if (n.id !== id) return n;
    const params = { ...n.params };
    if (value === null || value === "") delete params[key]; else params[key] = value;
    return { ...n, params };
  }) };
}

/** True when `to` can reach `from` following edges (so from -> to would close a cycle). */
export function reaches(g: Graph, start: string, goal: string): boolean {
  const seen = new Set<string>(); const stack = [start];
  while (stack.length) {
    const k = stack.pop()!;
    if (k === goal) return true;
    if (seen.has(k)) continue;
    seen.add(k);
    for (const e of g.edges) if (e.source === k) stack.push(e.target);
  }
  return false;
}

export function canConnect(g: Graph, from: string, to: string, port: string): { ok: true } | { ok: false; reason: string } {
  const a = g.nodes.find((n) => n.id === from), b = g.nodes.find((n) => n.id === to);
  if (!a || !b) return { ok: false, reason: "missing node" };
  if (from === to) return { ok: false, reason: "a node cannot connect to itself" };
  const out = DEF[a.type]?.output ?? null;
  if (!out) return { ok: false, reason: `${DEF[a.type]?.en ?? a.type} has no output` };
  const inp = DEF[b.type]?.inputs.find((p) => p.port === port);
  if (!inp) return { ok: false, reason: `${DEF[b.type]?.en ?? b.type} has no input '${port}'` };
  const okType = inp.type === "bool" ? out === "bool" : out === "series" || out === "number";
  if (!okType) return { ok: false, reason: `type mismatch: ${out} → ${inp.type === "bool" ? "condition" : "number/series"}` };
  if (g.edges.some((e) => e.source === from && e.target === to && e.target_port === port)) return { ok: false, reason: "already connected" };
  if (!inp.many && g.edges.some((e) => e.target === to && e.target_port === port)) return { ok: false, reason: `input '${port}' already has a connection` };
  if (reaches(g, to, from)) return { ok: false, reason: "this connection would create a cycle" };
  return { ok: true };
}
export function connect(g: Graph, from: string, to: string, port: string): Graph {
  const r = canConnect(g, from, to, port);
  if (!r.ok) throw new Error(r.reason);
  return { ...g, edges: [...g.edges, { source: from, source_port: "out", target: to, target_port: port }] };
}

/** A small valid starting graph: EMA(20) crosses above EMA(50) -> long, 2 ATR stop, 2R target, sizing from policy. */
export function sampleGraph(): Graph {
  let g = emptyGraph();
  g = addNode(g, "indicator", "fast", { x: 20, y: 30 }); g = setParam(g, "fast", "period", 20);
  g = addNode(g, "indicator", "slow", { x: 20, y: 120 }); g = setParam(g, "slow", "period", 50);
  g = addNode(g, "cross", "x", { x: 240, y: 70 });
  g = addNode(g, "entry", "entry", { x: 450, y: 70 });
  g = addNode(g, "stop_loss", "sl", { x: 450, y: 170 });
  g = addNode(g, "take_profit", "tp", { x: 450, y: 250 });
  g = addNode(g, "position_sizing", "ps", { x: 240, y: 250 });
  g = connect(g, "fast", "x", "a"); g = connect(g, "slow", "x", "b"); g = connect(g, "x", "entry", "condition");
  return g;
}

export interface CompileError { code: string; message: string; node_id: string | null; edge_index: number | null }
export interface CompileResult { ok: boolean; definition: Record<string, unknown> | null; errors: CompileError[]; warnings: CompileError[]; compiler_version: string;
  graph_sha256: string | null; definition_sha256: string | null }
