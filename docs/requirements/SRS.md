# Software Requirements Specification — Gold Trading System

Status: Phase 0 (foundation). Owner: product owner. Language: technical EN, user notes FA.

## 1. Purpose
A personal, professional trading workstation for gold (XAU/USD and the Iranian gold/coin market), built so it can grow into a multi-market, multi-user platform.

## 2. Scope by phase
| Phase | Scope | State |
|---|---|---|
| 0 | Architecture, contracts, DB schema, full UI on DEMO data, desktop shell, scripts, tests, docs | **this delivery** |
| 1 | Real market data (MT5, Iranian providers), backtest engine, AI gateway, persistence of strategies/risk | proposed |
| 2 | Paper trading, signals, Telegram, optimization with walk-forward | proposed |
| 3 | Live execution with owner-confirmed risk policy, reconciliation | proposed |

## 3. Functional requirements (traceable to UI pages)
| ID | Requirement | Phase 0 implementation |
|---|---|---|
| FR-01 | Dashboard with balance/equity/margin/P&L/drawdown, charts, positions, signals, news, health; range filters | `features/Dashboard.tsx` (DEMO) |
| FR-02 | Markets table: global gold, Iranian gold, coins, watchlists; bid/ask/spread/change/provider/timestamp/quality; search, sort, watchlist, compare, provider select, price alerts | `features/Markets.tsx` |
| FR-03 | Advanced chart: candles/line/area, MTF, multi-chart, indicators, drawing tools, S/R, OB, FVG, BOS/CHoCH, signals, past trades, news markers | `features/ChartPage.tsx` (ECharts) |
| FR-04 | Trading desk with order ticket and risk preview; submission disabled with visible reasons | `features/TradingDesk.tsx` |
| FR-05 | Strategy list (table/cards), version, status, validation; duplicate, archive, history, activate (paper) | `features/Strategies.tsx` |
| FR-06 | Strategy builder: visual node editor, code editor (Pine/MQL5/DSL) with static validation, natural-language builder | `features/Builder.tsx` |
| FR-07 | Backtest lab configuration and result layout; no fabricated results | `features/Backtest.tsx` |
| FR-08 | AI center: chat, provider/model, usage, errors, context | `features/AICenter.tsx` (no API calls) |
| FR-09 | Accounts & portfolio (MT5 demo/live, Iranian platform, manual) | `features/Accounts.tsx` |
| FR-10 | Deposits/withdrawals reporting only | `features/Funds.tsx` |
| FR-11 | Trade management (open/closed) | `features/Trades.tsx` |
| FR-12 | News & economic calendar with source per item | `features/News.tsx` |
| FR-13 | Analytics & reports | `features/Analytics.tsx` |
| FR-14 | Risk management settings, trading locked until confirmed | `features/Risk.tsx` + backend `core/safety.py` |
| FR-15 | Notification center with filters/read state | `features/Notifications.tsx` |
| FR-16 | System health & audit | `features/Health.tsx` (live backend + glass diagnostics) |
| FR-17 | Settings (15 sections) | `features/Settings.tsx` |
| FR-18 | First-run onboarding wizard (9 steps) | `features/Onboarding.tsx` |
| FR-19 | Emergency control (3 independent actions) | `layouts/Shell.tsx` (demo only, no side effects) |
| FR-20 | Command palette (Ctrl+K), no trading actions | `layouts/CommandPalette.tsx` |

## 4. Non-functional requirements
- **NFR-SEC**: loopback-only local API, per-launch token, fail closed, no secrets in git/logs, imported code never executed.
- **NFR-FIN**: Decimal for money, UTC timestamps, unknown specs = null.
- **NFR-UX**: FA/EN, true RTL/LTR, dark/light, WCAG 2.2 AA target, reduced motion, keyboard navigation.
- **NFR-PERF**: Liquid Glass must not degrade legibility; CSS fallback when WebGPU unavailable.
- **NFR-COST**: free/open-source tools only; nothing paid activated without owner approval.

## 5. Performance targets (owner goals, not guarantees)
Target win rate ≥ 70% is an owner goal. The system reports Win Rate together with Profit Factor, Expectancy, Max Drawdown, Sharpe (when valid), Net Profit, OOS performance and sample size, and never optimizes for win rate alone.

## خلاصه فارسی
این سند نیازمندی‌ها را به صفحات و فایل‌های واقعی کد نگاشت می‌کند. در فاز صفر همه داده‌ها نمایشی است و هیچ مسیر معامله واقعی وجود ندارد.
