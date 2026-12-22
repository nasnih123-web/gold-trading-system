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
      // Web panel: explicit VITE_GTS_API, the Vite dev/preview servers talk to the local backend, otherwise the UI is served
      // by the backend itself (web panel mode) and uses its own origin.
      const vitePort = typeof location !== "undefined" && ["5173", "4173", "3000"].includes(location.port);
      const origin = typeof location !== "undefined" && location.protocol.startsWith("http") && !vitePort ? location.origin : "http://127.0.0.1:8765";
      return { baseUrl: import.meta.env.VITE_GTS_API ?? origin, token: import.meta.env.VITE_GTS_TOKEN ?? "", source: "env" as const };
    })();
  }
  return cfg;
}

/** Web panel mode (local users): the session token from /auth/login lives in sessionStorage (cleared with the tab). */
export const SESSION_KEY = "gts.session";
export function authHeaders(c: BackendConfig): Record<string, string> {
  const h: Record<string, string> = {};
  if (c.token) h["X-GTS-Token"] = c.token;
  const s = typeof sessionStorage !== "undefined" ? sessionStorage.getItem(SESSION_KEY) : null;
  if (s) h.Authorization = `Bearer ${s}`;
  return h;
}

export async function apiGet<T>(path: string, timeoutMs = 4000): Promise<T> {
  const c = await backendConfig();
  const ctl = new AbortController();
  const id = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${c.baseUrl}/api/v1${path}`, { headers: authHeaders(c), signal: ctl.signal });
    if (!r.ok) {
      const d = await r.json().catch(() => null);
      throw new ApiError(r.status, typeof d?.detail === "string" ? d.detail : typeof d?.detail?.message === "string" ? `${d.detail.code}: ${d.detail.message}` : `HTTP ${r.status}`);
    }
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
  // The LIVE order endpoint is never called from the UI. Paper orders go to /execution/orders (simulated fills only).
  if (/\/trading\/orders/.test(path)) throw new Error("Live order endpoint is not callable from the UI.");
  const c = await backendConfig();
  const ctl = new AbortController();
  const id = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${c.baseUrl}/api/v1${path}`, { method, headers: { ...authHeaders(c), "Content-Type": "application/json" }, body: JSON.stringify(body), signal: ctl.signal });
    const data = await r.json().catch(() => null);
    if (!r.ok) {
      const d = data?.detail ?? (data?.error ? `${data.error}${data.reasons ? ": " + data.reasons.join(" ") : ""}` : undefined);
      const msg = typeof d === "string" ? d : d && typeof d === "object" && !Array.isArray(d) && typeof d.message === "string" ? `${d.code ?? ""}: ${d.message}` : Array.isArray(d) ? d.map((e: { loc?: unknown[]; msg: string }) => `${(e.loc ?? []).slice(1).join(".")}: ${e.msg}`).join("; ") : `HTTP ${r.status}`;
      throw new ApiError(r.status, msg);
    }
    return data as T;
  } finally { clearTimeout(id); }
}
export const apiPost = <T>(path: string, body: unknown, timeoutMs?: number) => apiSend<T>("POST", path, body, timeoutMs);
export const apiPut = <T>(path: string, body: unknown) => apiSend<T>("PUT", path, body);

// ---- strategies, backtests, specs, datasets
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
  contract_spec?: { source: "saved" | "inline"; verification: Verification; profile?: string; unit?: string; fx?: { from: string; to: string; rate: string; source: string | null } }; skipped_signals?: number; skipped_margin?: number;
  data_class?: DataClass; dataset_id?: string | null; reproducibility?: Reproducibility;
}
export interface RiskState {
  risk_per_trade: string | null; daily_loss_limit: string | null; weekly_loss_limit: string | null; monthly_loss_limit: string | null;
  maximum_drawdown: string | null; aggregate_risk_limit: string | null; maximum_positions: number | null; maximum_leverage: string | null;
  consecutive_loss_limit: number | null; enabled: boolean; confirmed_by_owner_at: string | null; status: "NOT_CONFIGURED" | "DRAFT" | "CONFIRMED" | "UNAVAILABLE";
  daily_drawdown_limit?: string | null; weekly_drawdown_limit?: string | null; require_stop_loss?: boolean; slippage_buffer_ticks?: string | null;
  expected_holding_nights?: number | null; quote_max_age_seconds?: number | null; quote_max_age_default_seconds?: number;
}
export type DrawdownPolicy = "OVERALL" | "DAILY" | "WEEKLY";
/** GET /trading/risk/state: unified equity snapshot + persisted drawdown state per PAPER account. */
export interface DrawdownStateRow {
  account_id: string; alias: string;
  equity: { status: "VALID" | "UNVERIFIED"; currency: string; balance: string; equity: string | null; unrealized_pnl: string | null; used_margin: string | null;
    free_margin: string | null; as_of: string; problems: string[]; open_positions: number;
    provenance?: string | null; demo_derived?: boolean; price_sources?: string[]; provenance_warning?: string | null };
  drawdown: { initialized: boolean; halted: boolean; high_water_mark?: string; hwm_at?: string; day_start_equity?: string; week_start_equity?: string;
    drawdown_pct?: Record<DrawdownPolicy, string> | null; halt_policy?: DrawdownPolicy | null; halt_reason?: string | null; halt_drawdown_pct?: string | null;
    halted_at?: string | null; resumed_at?: string | null; resume_note?: string | null };
  limits: Record<DrawdownPolicy, string | null>;
}
export interface WalkForwardFold {
  fold: number; train_window: [string, string]; test_window: [string, string]; best_params: Record<string, number> | null; train_score: number | null;
  result: { trades: number; profit_factor: number | null; net_profit: string; win_rate: number | null; max_drawdown: number | null; score: number | null } | null; note?: string;
}
export interface WalkForwardResult {
  is_demo: boolean; bar_count: number; objective: string; combinations: number; folds: WalkForwardFold[]; oos_combined: Stats;
  efficiency: number | null; params_stable_across_folds: boolean; warnings: string[];
  oos_equity_curve?: { t: string; equity: string }[]; oos_final_equity?: string; oos_max_drawdown?: number | null; id?: string | null;
}

// ---- Increment 3: broker-agnostic contract specs
export const SPEC_FIELDS = ["contract_size", "tick_size", "tick_value", "min_volume", "volume_step", "max_volume", "leverage", "margin_rate", "spread", "commission_per_lot_side"] as const;
export type SpecField = (typeof SPEC_FIELDS)[number];
export type Verification = "UNVERIFIED" | "USER_VERIFIED" | "PROVIDER_VERIFIED";
export type ContractSpecRow = { symbol: string; profile: string; exists: boolean; verification: Verification; source: string | null; verified_at: string | null;
  provider_source: string | null; provider_verified_at: string | null; account_currency: string | null; tick_value_currency: string | null;
  unit: "LOT" | "GRAM" | "MESGHAL" | "COIN" | "OUNCE"; grams_per_unit: string | null; purity: string | null; cross_currency: boolean; fx_rate: string | null;
  conversion_missing: boolean; missing_for_sizing: string[]; missing_for_margin: string[] } & Record<SpecField, string | null>;
export interface PositionSizeResult {
  symbol: string; status: "OK" | "BELOW_MIN_VOLUME" | "INSUFFICIENT_MARGIN" | "INCOMPLETE_SPEC" | "INVALID_INPUT" | "CURRENCY_CONVERSION_REQUIRED"; verification: Verification;
  volume_unit?: string; conversion?: { from: string; to: string; rate: string; source: string | null } | null; approvable?: boolean;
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
  same_engine_version?: boolean; reasons?: string[];
  data_sha256: { then: string; now: string }; result_sha256: { then: string; now: string } }
export async function apiDelete(path: string): Promise<void> {
  const c = await backendConfig();
  const r = await fetch(`${c.baseUrl}/api/v1${path}`, { method: "DELETE", headers: authHeaders(c) });
  if (!r.ok) { const d = await r.json().catch(() => null); throw new ApiError(r.status, typeof d?.detail === "string" ? d.detail : `HTTP ${r.status}`); }
}

export async function apiDel(path: string): Promise<void> { return apiDelete(path); }

// ---- v1.0: accounts, paper execution, signals, settings, AI, notifications
export interface AccountRow { id: string; alias: string; account_type: "PAPER" | "MANUAL" | "MT5_DEMO" | "MT5_LIVE" | "IRAN_PLATFORM"; currency: string; broker: string | null;
  account_number_masked: string | null; archived: boolean; balance: string; unrealized_pnl: string | null; equity: string | null;
  equity_status?: "VALID" | "UNVERIFIED"; equity_problems?: string[]; used_margin?: string | null; free_margin?: string | null; open_positions: number; connection: string; data_source: string; created_at: string;
  /** Review N7: DEMO when any price behind balance/equity/P&L was a synthetic DEMO quote. */
  provenance?: string | null; demo_derived?: boolean; price_sources?: string[]; provenance_warning?: string | null }
export interface OrderRow { id: string; account_id: string; symbol: string; side: "BUY" | "SELL"; order_type: string; volume: string; requested_price: string | null; executed_price: string | null;
  stop_loss: string | null; take_profit: string | null; status: string; mode: string; reason: string | null; idempotency_key: string; position_id: string | null; created_at: string; filled_at: string | null }
export interface PositionRow { id: string; account_id: string; account_alias?: string; symbol: string; side: "BUY" | "SELL"; volume: string; entry_price: string; stop_loss: string | null; take_profit: string | null;
  status: "OPEN" | "CLOSED"; mode: string; opened_at: string; closed_at: string | null; close_price: string | null; realized_pnl: string | null; commission: string; close_reason: string | null; unrealized_pnl: string | null;
  price_provenance?: string | null; demo_derived?: boolean; price_sources?: string[] }
export interface LedgerRow { id: string; account_id: string; occurred_at: string; entry_type: string; amount: string; currency: string; data_source: string; verification: string;
  reference: string | null; payment_method: string | null; provider: string | null; note: string | null }
export type Provenance = "REAL" | "PROVIDER_VERIFIED" | "USER_VERIFIED" | "USER_DECLARED" | "MANUAL" | "DEMO" | "FIXTURE" | "UNDECLARED";
export interface Staleness { state: "FRESH" | "STALE" | "NO_TIMESTAMP" | "FUTURE"; age_seconds: number | null; max_age_seconds: number }
export interface QualityScore { score: number; reasons: string[] }
/** bid/ask are null when the source gives only a last price (never invented); such a quote is never used for a fill. */
export interface QuoteRow { instrument_id: string; symbol: string; provider_id: string; bid: string | null; ask: string | null; last_price: string | null; change_pct: string | null; event_timestamp: string;
  data_quality: Provenance; provenance?: Provenance; is_demo: boolean; source?: string | null; source_timestamp?: string | null; received_timestamp?: string;
  delivery?: "REALTIME" | "DELAYED" | "SNAPSHOT" | "UNKNOWN"; staleness?: Staleness; quality?: QualityScore; unit?: string | null; fallback_reason?: string | null }
export interface ProviderHealth { status: string; enabled: boolean; last_success_at: string | null; last_error: string | null; last_error_at: string | null;
  consecutive_failures: number; next_retry_at: string | null; rate_limited_until: string | null; last_latency_ms: number | null }
export interface ProviderRow { id: string; name: string; market: "GLOBAL" | "IRAN"; requires_key: boolean; delivery: string; symbols: string[]; docs_url: string | null; terms_url: string | null;
  attribution: string | null; missing_configuration: string[]; health: ProviderHealth; last_update: string | null; secret_name: string; options: Record<string, unknown> }
export interface SignalRow { id: string; strategy: string; strategy_id: string; symbol: string; timeframe: string | null; direction: "BUY" | "SELL"; entry_price: string | null; stop_loss: string | null;
  take_profit: string | null; bar_time: string; expiration: string | null; reasons: string[] | null; data_class: string | null }
export interface NotificationRow { id: string; created_at: string; category: string; severity: "info" | "warning" | "critical"; title: string; body: string | null; read: boolean; telegram: boolean }
export interface ConnectorRow { name: string; kind: string; status: string; detail: string | null; capabilities: string[] }
export interface LiveStatus { locked: boolean; live_requested: boolean; reasons: string[]; paper_available: boolean }
export interface ExecStatus { live: LiveStatus; emergency: { stop_new_trades?: boolean; since?: string } }
export interface PlaceOrderResult { order: OrderRow; risk?: { ok: boolean; violations?: string[]; notes?: string[]; risk_amount?: string | null }; price_source?: string; idempotent_replay?: boolean }
export const newIdempotencyKey = () => `ui-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
export interface CalendarEventRow { id: string; source_id: string; title: string; country: string | null; currency: string | null; categories: string[]; impact: "HIGH" | "MEDIUM" | "LOW";
  impact_source: string; scheduled_at: string; time_precision: "EXACT" | "DATE_ONLY"; tentative: boolean; actual: string | null; forecast: string | null; previous: string | null;
  revised_previous: string | null; unit: string | null; actual_published_at: string | null; revisions: { at: string; field: string; old: string | null; new: string | null }[];
  provenance: Provenance; source_url: string | null; attribution: string | null; ingested_at: string }
export interface NewsItemRow { id: string; source_id: string; source_name: string; title: string; summary: string | null; url: string | null; language: string | null;
  published_at: string | null; ingested_at: string; freshness: "NEW" | "RECENT" | "OLD" | "UNDATED" | "FUTURE_DATED"; categories: string[]; trust: string; provenance: Provenance;
  attribution: string | null; duplicate_of: string | null; injection_signals: string[] | null }
export interface NewsSourceRow { id: string; name: string; kind: "news" | "calendar"; requires_key: boolean; network: boolean; url: string | null; terms_url: string | null;
  attribution: string | null; trust: string; missing_configuration: string[]; enabled: boolean; status: string; health: ProviderHealth }
