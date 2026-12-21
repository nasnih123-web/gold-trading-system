/**
 * Backend client. In the desktop app the Tauri shell supplies the base URL and per-launch token through the
 * `backend_config` command. In the web panel (dev) they come from VITE_GTS_API / VITE_GTS_TOKEN.
 * There is intentionally no function that submits orders.
 */
export interface BackendConfig { baseUrl: string; token: string; source: "tauri" | "env" }

interface TauriInternals { invoke: (cmd: string, args?: unknown) => Promise<unknown> }
declare global { interface Window { __TAURI_INTERNALS__?: TauriInternals } }

export const isTauri = () => typeof window !== "undefined" && !!window.__TAURI_INTERNALS__;

let cfg: Promise<BackendConfig> | null = null;
export function backendConfig(): Promise<BackendConfig> {
  if (!cfg) {
    cfg = (async () => {
      if (isTauri()) {
        const r = (await window.__TAURI_INTERNALS__!.invoke("backend_config")) as { base_url: string; token: string };
        return { baseUrl: r.base_url, token: r.token, source: "tauri" as const };
      }
      return { baseUrl: import.meta.env.VITE_GTS_API ?? "http://127.0.0.1:8765", token: import.meta.env.VITE_GTS_TOKEN ?? "", source: "env" as const };
    })();
  }
  return cfg;
}

export async function apiGet<T>(path: string, timeoutMs = 4000): Promise<T> {
  const c = await backendConfig();
  const ctl = new AbortController();
  const id = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${c.baseUrl}/api/v1${path}`, { headers: { "X-GTS-Token": c.token }, signal: ctl.signal });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return (await r.json()) as T;
  } finally { clearTimeout(id); }
}

export interface SystemHealth {
  phase: number; version: string; server_time_utc: string;
  components: { name: string; status: string; detail?: string | null }[];
  trading: { locked: boolean; reasons: string[] };
}

/** Error carrying the backend's message (FastAPI `detail`) so the UI can show *why* a request failed. */
export class ApiError extends Error { constructor(public status: number, message: string) { super(message); } }

async function apiSend<T>(method: "POST" | "PUT", path: string, body: unknown, timeoutMs = 60000): Promise<T> {
  if (/\/trading\/(orders|emergency)/.test(path)) throw new Error("Order endpoints are not callable from the UI.");
  const c = await backendConfig();
  const ctl = new AbortController();
  const id = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${c.baseUrl}/api/v1${path}`, { method, headers: { "X-GTS-Token": c.token, "Content-Type": "application/json" }, body: JSON.stringify(body), signal: ctl.signal });
    const data = await r.json().catch(() => null);
    if (!r.ok) {
      const d = data?.detail;
      const msg = typeof d === "string" ? d : Array.isArray(d) ? d.map((e: { loc?: unknown[]; msg: string }) => `${(e.loc ?? []).slice(1).join(".")}: ${e.msg}`).join("; ") : `HTTP ${r.status}`;
      throw new ApiError(r.status, msg);
    }
    return data as T;
  } finally { clearTimeout(id); }
}
export const apiPost = <T>(path: string, body: unknown, timeoutMs?: number) => apiSend<T>("POST", path, body, timeoutMs);
export const apiPut = <T>(path: string, body: unknown) => apiSend<T>("PUT", path, body);

// ---- Phase 1 contracts
export interface StrategyRow {
  id: string; name: string; status: string; archived: boolean; updated_at: string; version: number | null; version_id: string | null;
  source_type: string | null; definition: Record<string, unknown> | null; validation_status: string | null; execution_mode: string | null; backtest_runs: number;
}
export interface Stats {
  total_trades: number; win_rate: number | null; loss_rate: number | null; net_profit: string; profit_factor: number | null; expectancy: string | null;
  average_win: string | null; average_loss: string | null; average_duration_bars: number | null;
}
export interface BacktestResult {
  id: string | null; data_source: "DEMO" | "CSV" | "DATASET"; is_demo: boolean; bar_count: number; first_bar: string; last_bar: string; execution_model: string;
  metrics: Stats & { max_drawdown: number | null; sharpe_ratio: number | null; final_equity: string; return_pct: number };
  in_sample: Stats; out_of_sample: Stats; monthly_returns: { month: string; return_pct: number | null }[];
  equity_curve: { t: string; equity: string }[]; drawdown_curve: { t: string; drawdown_pct: number }[];
  monte_carlo: { runs: number; max_drawdown_p50: number; max_drawdown_p95: number; final_equity_p5: number; final_equity_p50: number; probability_of_loss: number; probability_of_ruin: number } | null;
  walk_forward: null;
  trades: { direction: string; entry_time: string; exit_time: string; entry_price: string; exit_price: string; stop_loss: string; take_profit: string | null; volume: string; pnl: string; commission: string; exit_reason: string; segment: string }[];
  warnings: string[];
  contract_spec?: { source: "saved" | "inline"; verification: "VERIFIED" | "UNVERIFIED" }; skipped_signals?: number; skipped_margin?: number;
  data_class?: DataClass; dataset_id?: string | null; reproducibility?: Reproducibility;
}
export interface RiskState {
  risk_per_trade: string | null; daily_loss_limit: string | null; weekly_loss_limit: string | null; monthly_loss_limit: string | null;
  maximum_drawdown: string | null; aggregate_risk_limit: string | null; maximum_positions: number | null; maximum_leverage: string | null;
  enabled: false; confirmed_by_owner_at: null; status: "NOT_CONFIGURED" | "DRAFT" | "UNAVAILABLE";
}
export interface WalkForwardFold {
  fold: number; train_window: [string, string]; test_window: [string, string]; best_params: Record<string, number> | null; train_score: number | null;
  result: { trades: number; profit_factor: number | null; net_profit: string; win_rate: number | null; max_drawdown: number | null; score: number | null } | null; note?: string;
}
export interface WalkForwardResult {
  is_demo: boolean; bar_count: number; objective: string; combinations: number; folds: WalkForwardFold[]; oos_combined: Stats;
  efficiency: number | null; params_stable_across_folds: boolean; warnings: string[];
}

// ---- Increment 3: broker-agnostic contract specs
export const SPEC_FIELDS = ["contract_size", "tick_size", "tick_value", "min_volume", "volume_step", "max_volume", "leverage", "margin_rate", "spread", "commission_per_lot_side"] as const;
export type SpecField = (typeof SPEC_FIELDS)[number];
export type ContractSpecRow = { symbol: string; exists: boolean; verification: "VERIFIED" | "UNVERIFIED"; source: string | null; verified_at: string | null;
  account_currency: string | null; missing_for_sizing: string[]; missing_for_margin: string[] } & Record<SpecField, string | null>;
export interface PositionSizeResult {
  symbol: string; status: "OK" | "BELOW_MIN_VOLUME" | "INSUFFICIENT_MARGIN" | "INCOMPLETE_SPEC" | "INVALID_INPUT"; verification: "VERIFIED" | "UNVERIFIED";
  volume: string | null; risk_budget: string | null; loss_per_lot_at_stop: string | null; risk_at_volume: string | null; risk_pct_at_volume: string | null;
  risk_pct_at_min_volume: string | null; margin_required: string | null; missing_fields: string[]; reasons: string[];
}

// ---- Increment 4: historical data store & reproducibility
export type DataClass = "DEMO" | "FIXTURE" | "REAL" | "UNDECLARED";
export interface DatasetRow {
  id: string; symbol: string; timeframe: string; data_class: Exclude<DataClass, "UNDECLARED">; source_label: string; original_filename: string | null;
  file_sha256: string | null; data_sha256: string; bar_count: number; first_bar: string; last_bar: string; timezone: string; created_at: string; duplicate?: boolean;
  validation: { bar_count: number; declared_step_minutes: number; modal_step_minutes: number | null; timeframe_matches: boolean | null; gaps_total: number;
    gaps_weekend: number; gaps_other: number; largest_gap_minutes: number; gap_examples: [string, string][]; flat_bars: number; warnings: string[] };
}
export interface Reproducibility { engine_version: string; data_sha256: string; config_sha256: string; result_sha256: string; reproducible_from_storage: boolean }
export interface ReproduceResult { run_id: string; reproducible: boolean; data_match: boolean; result_match: boolean; engine_version_then: string; engine_version_now: string;
  data_sha256: { then: string; now: string }; result_sha256: { then: string; now: string } }
export async function apiDelete(path: string): Promise<void> {
  const c = await backendConfig();
  const r = await fetch(`${c.baseUrl}/api/v1${path}`, { method: "DELETE", headers: { "X-GTS-Token": c.token } });
  if (!r.ok) { const d = await r.json().catch(() => null); throw new ApiError(r.status, typeof d?.detail === "string" ? d.detail : `HTTP ${r.status}`); }
}
