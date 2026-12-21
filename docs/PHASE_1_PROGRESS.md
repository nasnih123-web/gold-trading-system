# Phase 1 — Increment 1 (owner said "continue building", 2026-12-21)

Scope chosen: only work that needs **no owner decision and no paid service**. Still waiting on the owner: broker/MT5 account, Iranian data provider, AI keys, risk values, light palette.

## Delivered
| Area | What | Where |
|---|---|---|
| Strategy rules | Safe declarative JSON definition (indicators SMA/EMA/RSI/ATR/highest/lowest; conditions cross_above/cross_below/gt/lt; all/any groups; SL atr/percent/points; TP r_multiple/percent/points). Interpreted by fixed functions — no eval/exec, extra keys rejected. 3 templates. | `backend/app/modules/strategies/rules.py` |
| Backtest engine | Deterministic, next-bar-open fills, spread/slippage against the trader, commission per lot per side, stop-before-target in the same bar, gaps fill at open, one position, Decimal money, account stop when equity ≤ 0, IS/OOS split, monthly returns, drawdown curve (floored at 0 equity), Monte Carlo trade-order resampling with probability of loss and of ruin. Walk-forward deliberately `null` until the optimizer exists. | `backend/app/modules/backtesting/engine.py` |
| Real data path | CSV import of the owner's own history (MT5 export format supported) with validation (OHLC consistency, duplicates, timestamps). | `backtesting/csv_import.py` |
| Persistence | Strategies with immutable versions, duplicate, archive; risk **draft** (never enables trading, never marks confirmed, audited); backtest runs stored. Migration `0002_backtest_runs` is explicit; `0001` frozen to its Phase 0 tables. | `api/routes/strategies.py`, `api/routes/backtests.py`, `api/routes/trading.py`, `alembic/versions/0002_backtest_runs.py` |
| UI | Backtest Lab runs the real engine (DEMO or CSV), shows 12 metrics, warnings, IS vs OOS, equity, drawdown, monthly, trades, Monte Carlo; contract size must be entered (never assumed). Strategies list from DB. Risk page loads/saves drafts. DEMO badges disappear only where data is real. | `frontend/src/features/{Backtest,Strategies,Risk}.tsx` |

## New API
`GET/POST /strategies`, `GET /strategies/templates`, `POST /strategies/validate`, `GET /strategies/{id}`, `POST /strategies/{id}/versions|duplicate|archive`, `POST /backtests`, `GET /backtests`, `PUT /trading/risk/draft`. All require `X-GTS-Token`. Order routes still return 423.

## Evidence (`docs/evidence/phase1.txt`)
Backend 38/38 tests (incl. hand-computed fill/stop/target/gap/cost cases), ruff + mypy clean (57 files), Alembic up/down on PostgreSQL 17; frontend 46/46, tsc/eslint clean; Playwright E2E against live backend + PostgreSQL in EN and FA: 0 console errors. Screenshots: `docs/evidence/screenshots/phase1/`.

## Finding the owner should see
On DEMO candles, the EMA template with **$100 capital and 0.01 lot XAUUSD (contract 100)** lost the whole account: an ATR stop on H1 is roughly $13–18 per trade, i.e. 13–18% of capital per trade. The engine now stops trading at zero equity and the Monte Carlo reports probability of ruin. This is a sizing problem, not a strategy verdict (the data is synthetic). Before any real trading, risk per trade must be set so that 0.01 lot fits — which may require a broker offering smaller than 0.01 lot or a larger account.

## Not done in this increment
MT5 connector, Iranian provider, AI gateway, optimizer/walk-forward, visual-builder → rules compiler, chart drawing persistence, Windows validation (still NOT TESTED here).

---

# Phase 1 — Increment 2 (owner: "continue; broker not decided yet", 2026-12-21)

Still broker-independent. No connector, no orders, no paid service.

## Delivered
| Area | What |
|---|---|
| Risk-based sizing | `sizing: "risk"` — lots = equity × risk% ÷ (stop distance × contract size), **rounded down** to `lot_step`, capped at `max_lot`. If the result is below `min_lot` the signal is **skipped, never upsized**, and counted (`skipped_signals`) with a warning. Min lot / lot step are inputs because they are broker-specific. |
| Walk-forward | `POST /backtests/walk-forward`: grid search (≤ 200 combinations, ≤ 1,200 engine runs) on rolling windows; parameters chosen on `train_ratio` segments and judged only on the next unseen segment, with indicator warm-up that takes no entries. Reports per-fold chosen params, train score, test results, combined unseen stats, efficiency (OOS ÷ IS) and parameter stability. Invalid parameter paths and oversize grids → 422. |
| Rule Builder | New first tab in Strategy Builder: indicators, long/short conditions (ALL/ANY), stop/target. Produces exactly the backend `StrategyDefinition`, validates on the server, saves as DRAFT / ANALYSIS_ONLY. The old node canvas is labelled "preview". |
| UI | Backtest Lab: sizing switch (fixed / % risk with min lot, lot step), Walk Forward tab with parameter lists from the selected strategy. Strategies list newest first. Backend warnings render with `dir="auto"` in Persian. |

## Evidence (`docs/evidence/phase1-inc2.txt`)
Backend 42/42 (new: rounding/skip sizing, warm-up, walk-forward window order, grid validation, endpoint), ruff + mypy clean (58 files). Frontend 48/48 (new: Rule Builder → definition mapping), tsc/eslint clean. Playwright E2E EN + FA against live backend + PostgreSQL 17: builder validates and saves, saved strategy listed, % risk on $100 shows the skip warning, walk-forward runs in ~0.35 s, 0 horizontal overflow, 0 console errors.

## Findings for the owner (DEMO data — sizing facts, not strategy verdicts)
* XAUUSD H1, 2×ATR stop, contract 100, min lot 0.01, 1% risk: **$1,000 → 0 trades** (every signal skipped), **$1,500 → 3 of 112**, **$2,000 → 73**, **$5,000 → all signals, 0.02–0.03 lot**. Rough rule: 1% risk on gold with an H1 ATR stop needs about **$1,500–2,000 per 0.01 lot**, unless the broker allows smaller lots (some cent/micro accounts do) or the stop is tighter (lower timeframe).
* Walk-forward on the EMA template: best params changed in every fold, efficiency 0.21–0.39 — the in-sample optimum did not carry over. This is the guard working: optimisation alone would have looked good.

## Still not done
MT5 / broker connector (waiting on broker), Iranian data provider, AI gateway, chart drawing persistence, MQL5/Pine → rules converter, Windows / installer / real-GPU Liquid Glass (NOT TESTED in this sandbox).
