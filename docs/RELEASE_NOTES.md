# Gold Trading System v1.0.0 (pre-release)

First installable Windows build. **Paper trading only — live trading is locked; no real broker order can be sent.
Not financial advice.** The installers are unsigned: SmartScreen → *More info* → *Run anyway*. Verify files against
`SHA256SUMS.txt`.

## Downloads
- `Gold Trading System_1.0.0_x64-setup.exe` — per-user NSIS installer (recommended)
- `Gold Trading System_1.0.0_x64_en-US.msi` — MSI installer
- `GoldTradingSystem_1.0.0_x64_portable.zip` — portable (keep `gts-backend\` next to the exe)

## Included
- Tauri 2 desktop shell with a bundled backend sidecar (SQLite in `%APPDATA%`, migrations on start, free loopback port, per-launch token, watchdog).
- Data store: CSV import with source time zone, validation, labelled DEMO dataset; manual quotes.
- Strategies: templates, Rule Builder (entry/exit groups, trailing stop, time exit), versions/history, partial Pine → DSL.
- Backtest engine 1.5.0 (spread, commission, swap, stop-out, trailing/time exit), Monte Carlo, stored reproducible walk-forward.
- Paper execution: idempotent orders, risk gate, SL/TP/limit/stop, emergency stop, reconciliation, ledger.
- Contract specs per profile with USER/PROVIDER verification, explicit FX conversion, Iranian units.
- Read-only MT5 connector, OpenRouter/Groq AI gateway, Telegram notifier, in-app notifications, audit log.
- UI on real backend data or honest empty / not-configured states; Persian + English, dark + light.

## Known limitations
See `KNOWN_ISSUES.md`. Most important: no live data provider or news feed bundled; not tested on a real user PC/GPU
(CI runner only); Liquid Glass GPU path unverified; no license chosen yet.
