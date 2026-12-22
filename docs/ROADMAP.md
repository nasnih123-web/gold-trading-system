# Roadmap and status

Status as of **1.1.0-rc.1** (2026-12-23, branch `feature/roadmap-completion`, not merged, not tagged). The roadmap
completion mission (Increments 0–10) is reported item by item in
[FINAL_ROADMAP_COMPLETION_REPORT.md](FINAL_ROADMAP_COMPLETION_REPORT.md); per-increment reports are in
[reports/](reports/). Status words: PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

| Phase | Scope | Status |
|---|---|---|
| 0 — Foundation | Architecture, design system, UI shell, backend skeleton, contracts | **Done** (v1.0.0) |
| 1 — Real data & research | Data store, backtest, strategies, Rule Builder, contract specs, MT5 read-only, AI gateway, packaging | **Done** — 1.1 adds provider architecture, Iranian units, news/calendar, chart drawings, SMC, flow-canvas compiler. **No market-data / news provider chosen (OWNER DECISION)**; SMC not validated on real data (NOT TESTED). |
| 2 — Signals, paper & forward testing | Signals, paper execution, risk engine, forward testing | **Done (paper)** — risk engine rewritten (Inc 1), forward testing added (Inc 6). LIVE forward tests only on FIXTURE ticks: **BLOCKED** until a provider is chosen. |
| 3 — Live execution | Broker adapter, live reconciliation, safety gate, owner approval | **Architecture ready, LOCKED** — contract, lifecycle, coordinator, simulator, Live Safety Gate and approval workflow (Inc 8). No broker adapter (`LIVE_ADAPTER_NOT_INCLUDED`); broker + country are an **OWNER DECISION**. MT5 demo test **BLOCKED**. |
| 4 — Cloud & multi-user | Auth, sessions, RBAC, tenant isolation, deployment | **Hardened, not deployed** — Inc 9; production stack smoke-tested in CI. Host, domain, backups and organisation model are **OWNER DECISIONS**. |
| Release readiness | CI, Windows install / upgrade / uninstall, audits, SBOM, docs | **Release candidate 1.1.0-rc.1** — Inc 10. Code signing and project license are **OWNER DECISIONS**; GPU / real-PC behaviour **NOT TESTED**. |

## Next steps (owner to decide and prioritise)
1. Independent read-only review of the draft PR (mission §16), then the owner's merge decision.
2. Choose a market-data provider (global + Iranian) and a news / calendar provider; supply keys.
3. Choose broker + country, then a broker adapter and a read-only demo test (MT5 demo or the broker's API).
4. Confirm risk-policy values, drawdown boundary, quote max age, swap rollover time, session DST handling.
5. Code-signing route, project license, cloud host / domain / backup policy.
6. Test on a real Windows PC with a GPU (Liquid Glass / WebGPU, long session).
