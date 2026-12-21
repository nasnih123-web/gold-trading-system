# MetaTrader 5 Integration (design only — nothing connected)

- Official Python package `MetaTrader5` talks to a **running MT5 terminal on the same Windows machine** via IPC. It is Windows-only; it cannot run inside a Linux container.
- Therefore the connector is a **separate process** (`mt5-connector`) that runs next to the terminal (owner PC or Windows VPS) and talks to the backend over an authenticated channel. The backend never imports `MetaTrader5` (enforced by a test).
- Interface: `app/modules/execution/interfaces.py::BrokerAdapter` (submit/cancel/reconcile) and `portfolio::PortfolioSource`; market data via `market_data::MarketDataProvider`.
- Planned calls (Phase 1 read-only): `initialize`, `account_info`, `symbol_info` (contract size, volume step, tick size → fills the nulls in `instruments`), `copy_rates_range`, `copy_ticks_range`, `positions_get`, `orders_get`.
- Phase 3 only: `order_check` → `order_send` behind RiskEngine, idempotency, and post-trade reconciliation; `UNKNOWN` state freezes trading.
- Capital < $100: requires a broker offering micro lots (0.01) on XAUUSD and low minimum deposit; broker/country not chosen yet (open question).
