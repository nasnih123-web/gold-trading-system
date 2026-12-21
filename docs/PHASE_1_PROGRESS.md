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
