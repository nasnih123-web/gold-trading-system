# Increment 6 — Forward Testing

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §8 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** there is now an independent forward-testing system. A run fixes one strategy version (by id and by
definition hash), one symbol, one timeframe and one data source, evaluates only bars that are closed at decision time,
records every decision when it is made (hash-chained), and turns entries into real paper orders through the normal
order path and risk engine. Two modes: **LIVE** (bars built from the ticks of a configured market-data provider) and
**REPLAY** (a stored dataset walked bar by bar, labelled REPLAY everywhere). No market-data provider is connected in
this environment, so LIVE was exercised only on FIXTURE ticks written by tests; nothing here is evidence about real
market performance.

## 1. Commits

| Commit | Content |
|---|---|
| `5bd90f0` | `risk_engine.py`: replay quote context (REPLAY-labelled, one sandboxed account + one symbol, replay clock for drawdown day/week keys); `trading.py`: `place_order(allowed_quote_qualities=…)` (only tightens), replay-account guards, paper loop skips replay accounts, fills/closes use the replay clock inside the context |
| `192cd68` | Models + migration `0010_forward_testing`: `forward_runs`, `forward_decisions`, `forward_trades` |
| `2c3d7db` | `app/services/forward.py` (engine), `app/modules/forward/metrics.py` (report), `app/api/routes/forward.py` (API), background loop (`forward_process_interval_seconds`, default 30 s; off in tests) |
| `14d1191` | `tests/test_inc06_forward.py` (14), `tests/test_inc06_postgres.py` (9 on PostgreSQL) |
| `6ae79cd` | Frontend `features/ForwardTest.tsx` (fa/en), nav + route `/forward`, structured API error codes; `frontend/tests/forward.test.tsx` (3) |
| this report commit | report, evidence, KNOWN_ISSUES #41/#54–#58 |

## 2. Capabilities (§8 list)

| # | Item | Status | Where / evidence |
|---|---|---|---|
| 1 | Choose strategy version | FIXED | `POST /forward/runs` `strategy_version_id`; definition validated; `strategy_definition_sha256` stored; a changed definition stops the run (`STRATEGY_CHANGED`, test `test_tampering_is_detected_and_definition_change_stops_the_run`) |
| 2 | Choose symbol | FIXED | catalogue symbol required (`ensure_instrument`) |
| 3 | Choose timeframe | FIXED | M1…W1; REPLAY dataset must match symbol + timeframe (`DATASET_MISMATCH` test) |
| 4 | Choose provider or dataset | FIXED | LIVE: `provider_id` + PAPER account; refused without ticks (409) or with DEMO / UNDECLARED provenance. REPLAY: `dataset_id`, spread, slippage, start balance |
| 5 | Signal only on valid new data | FIXED | LIVE: only bars whose close ≤ now, built from ticks of ONE provenance equal to the run's data class (else `SKIPPED_INVALID`); bars that closed before the run started are history only; a bar seen more than `max_decision_delay_bars` late is `SKIPPED_LATE` and never traded (test `test_live_decides_only_on_fresh_closed_bars…`). REPLAY: decision on bar *i*'s close, execution at bar *i+1*'s open |
| 6 | Record decision at occurrence time | FIXED | `forward_decisions`: data timestamp (bar close), `decided_at`, action, reasons, reference price, stop/target rule; committed **before** any order is attempted |
| 7 | Entry / exit price | FIXED | `forward_trades.entry_price / exit_price` (from the paper order / position) |
| 8 | Spread and slippage | FIXED | entry/exit spread; slippage = adverse distance between fill and quoted side price (REPLAY: configured; LIVE paper fills at the quote → 0, stated, not invented); signal-to-fill drift is visible from `entry_reference` |
| 9 | Commission and swap | FIXED / OWNER DECISION | commission from the contract spec (paper ledger); swap = UTC nights × spec swap rate, booked as a SWAP ledger entry at close — rollover 00:00 UTC is an assumption (#41) |
| 10 | Paper position | FIXED | entries go through `trading.place_order` (emergency stop, idempotency, drawdown halt, spec, volume, quote validity, margin, risk per trade, aggregate risk …); test asserts one PAPER order per trade, key `fwd:<run>:<seq>`, and that forward net P&L reconciles with the paper ledger to the cent |
| 11 | Record result | FIXED | gross, commission, swap, spread cost, net, equity before, bars held, exit reason; record hash per trade |
| 12 | Performance report | FIXED | see §4 |
| 13 | Backtest vs forward | FIXED | `GET /forward/runs/{id}/compare?backtest_id=` side by side; separate tables; mismatched version / symbol / timeframe / data class warned |

## 3. Immutability / traceability

| Field | Stored in | Status |
|---|---|---|
| Strategy definition hash | `forward_runs.strategy_definition_sha256` (canonical SHA-256), re-checked every step | FIXED |
| Strategy version | `strategy_version_id` + `strategy_version` | FIXED |
| Engine version | `engine_version = forward-engine/1.0.0` | FIXED |
| Data source | `data_source`, `data_class`, `provider_id` / `dataset_id` (+ dataset SHA-256 in config) | FIXED |
| Data timestamp | `forward_decisions.bar_close_time` | FIXED |
| Config hash | `config_sha256` over mode, version, definition hash, symbol, timeframe, source, class, engine, cost model | FIXED |
| Result hash | `result_sha256` over metrics + trades (report) | FIXED |
| Decision timestamp | `forward_decisions.decided_at` | FIXED |
| Execution timestamp | `forward_decisions.executed_at`, `forward_trades.entry_time / exit_time` | FIXED |
| Tamper evidence | each decision's `record_sha256` chains to the previous (genesis = config hash); `GET /forward/runs/{id}/verify` (test edits seq 10 → `broken_at_seq: 10`) | FIXED |
| DB-level immutability (triggers / append-only role) | — | OPEN (#56) |

## 4. Performance report (`app/modules/forward/metrics.py`)

Win rate · profit factor (None without a loss, never ∞) · expectancy · net profit · max drawdown (amount and fraction of
peak, closed-trade equity) · **Sharpe and Sortino per trade, not annualised, risk-free 0** (Sharpe: sample SD; Sortino:
downside deviation, target 0; None for n < 2 / zero dispersion / no losing trade) · average win / loss · trade count ·
exposure (time in position / observed period) · max consecutive losses · average slippage · commission, swap, spread
cost, total costs. Warnings: no trades; n < 30 "anecdotal"; n < 100 "not statistically significant"; REPLAY; non-verified
data class. **PASS** — `test_metrics_match_hand_computed_example` checks every figure against a hand calculation written
in the test (5 trades: WR 0.4, PF 2.4, expectancy 35.00, DD 75.00 = 75/10250, exposure 0.5, Sharpe/Sortino recomputed).

## 5. Restart, duplicates, concurrency, look-ahead

| Requirement | Status | Evidence |
|---|---|---|
| Stop / restart does not re-run a signal | FIXED / CI-VERIFIED | persisted `cursor_bar_time` + `state`; 22 small steps with stop/start ≡ one full run (identical trades and metrics), SQLite + PostgreSQL |
| No duplicate orders after a crash | FIXED / CI-VERIFIED | crash injected between order commit and trade record → restart re-uses the same order via its idempotency key (`test_crash_between_order_and_trade_record…`); LIVE recovery marks a PENDING decision without an order `NOT_EXECUTED` (no late trade) |
| DB refuses a second decision for a bar | FIXED / CI-VERIFIED | UNIQUE(run_id, bar_time), UNIQUE(run_id, seq), UNIQUE(entry_decision_id) |
| Concurrency | FIXED / CI-VERIFIED | two threads × 20 steps on one run: 300 unique decisions, orders = trades, chain valid — file SQLite and PostgreSQL |
| No look-ahead | PASS | decisions on a dataset truncated at bar 320 equal the full-dataset decisions for every earlier bar; every execution time ≥ its decision's data timestamp; replay trades equal the backtest engine's trades on the same data (entry time/price, exit price, net P&L) |

## 6. Replay mode

Labelled `REPLAY - historical dataset, not live` in the run, every decision (`bar.replay = true`), the report warnings,
the comparison and the UI badge. Runs on a dedicated PAPER account (`broker = "REPLAY"`, own starting balance) that
manual orders cannot touch (409 `REPLAY_ACCOUNT`, test) and the live paper loop skips. The replay quote is the bar open
± half the configured spread (+ slippage on the filled side), `data_quality = "REPLAY"`, valid only inside the replay
engine for that account and symbol (`REPLAY_CONTEXT_MISMATCH` otherwise). Intrabar SL/TP use the backtest's rules (stop
first; gaps fill at the open) and are labelled with the bar's open time. An open position at the end of the dataset is
closed at the last close (`END_OF_DATA`, like the backtest).

## 7. Frontend

`/forward` (nav “Forward Testing / آزمون فوروارد”): create LIVE / REPLAY runs, start / stop / process, run list, report
(metrics, warnings, trades, traceability hashes, chain status), side-by-side backtest comparison. **PASS** (component
tests en + fa; typecheck/lint). Not exercised in a real WebView2 session (#58).

## 8. Tests and CI

* Local: `tests/test_inc06_forward.py` 14 passed; with `tests/test_inc06_postgres.py` on PostgreSQL 17 23 passed
  (`evidence/inc06/inc06_pytest_forward_sqlite_postgres.txt`). Full backend suite 393 passed, 49 skipped (PostgreSQL
  modules skip without `GTS_TEST_PG_URL`).
* CI (workflow_dispatch): see `evidence/inc06/CI_RUNS.md`.

## 9. Remaining / limits

| # | Item | Status |
|---|---|---|
| 54 | No live market-data provider is connected: LIVE forward tested only on FIXTURE ticks; no real forward result exists | BLOCKED (owner provider decision, #35) |
| 55 | LIVE needs indicator warm-up from the provider's own ticks (no dataset prepended); fixed volume only (no risk-% sizing); trailing stops are not applied by the forward engine | OPEN |
| 56 | Immutability is application-level + hash chain; no DB triggers / append-only role | OPEN |
| 57 | Rolling realized-loss windows of the risk gate use wall-clock ledger times, so in REPLAY they do not follow replay time (drawdown day/week keys do) | OPEN |
| 41 | Swap rollover time assumed 00:00 UTC | OWNER DECISION |
| 58 | Forward page not exercised in a real WebView2 / desktop session | NOT TESTED |
