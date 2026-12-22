# Roadmap and status

Status as of v1.0.0 (2026-12-22). Each later phase starts only after owner approval.

| Phase | Scope | Status |
|---|---|---|
| 0 — Foundation | Architecture, design system, UI shell, backend skeleton, contracts | **Done** |
| 1 — Real data & research | Historical data store (CSV), backtest engine, strategies + versions, Rule Builder, contract specs, read-only MT5 connector, AI gateway, sidecar packaging, Windows installer | **Done** — MT5 untested against a real terminal; no Iranian data provider chosen (owner decision) |
| 2 — Signals & paper trading | Signal scan, paper execution, risk gate, Telegram, walk-forward / Monte Carlo, Pine → DSL (partial) | **Done (paper)** — signals run on stored data, not a live feed |
| 3 — Live execution | Broker order adapter, owner-confirmed risk policy, live reconciliation, code signing | **Locked / not started** — gate and policy checks exist; no live adapter by design |
| 4 — Cloud & multi-user | Local multi-user auth + web panel mode | **Partial** — local only; no VPS deployment, no remote access hardening |

Next candidates (owner to prioritise): live/near-live data provider (global + Iranian), news & economic calendar provider,
flow-canvas compiler, chart drawing tools and pattern detectors, code signing, license choice.
