# System Architecture

## Style
**Modular monolith.** One FastAPI process with strict module boundaries (`backend/app/modules/*`), each exposing a `Protocol` interface. No microservices in v1 — they would add deployment and consistency cost with no benefit at this scale. A module can be extracted later because callers depend on its interface, not its internals.

```
┌──────────────── Windows PC (Local Mode) ────────────────┐
│ Tauri 2 shell (Rust)                                     │
│  ├─ WebView2 ── React UI (shared with web panel)         │
│  │      │ HTTP + X-GTS-Token (per-launch, 256-bit)       │
│  ├─ backend supervisor ──spawn/health/restart──┐         │
│  └─ tray, single-instance, notifications       │         │
│                                                 ▼         │
│  Python FastAPI on 127.0.0.1:8765 (loopback only)        │
│   modules: market_data, instruments, strategies, ...     │
│        │                                                 │
│  PostgreSQL (dev: Docker on 127.0.0.1:5432)               │
│        │ (Phase 1+)                                      │
│  MT5 Connector (separate process) ── MetaTrader 5 term.  │
└──────────────────────────────────────────────────────────┘
Cloud Mode: same backend on a VPS behind TLS reverse proxy + real auth;
UI (web or desktop) connects remotely; MT5 connector on a Windows VPS.
```

## Key decisions
| Decision | Why |
|---|---|
| Tauri 2 + Rust shell | Native window, small installer, WebView2 on Windows, Rust owns OS integration (process supervision, tray). |
| Python backend | Data/finance/ML ecosystem; official `MetaTrader5` Python package is Windows-only, so the connector stays a separate Windows process. |
| React + Vite + TS, shared between desktop and web | One design system, one codebase. HashRouter so it works from `tauri://` and static hosting. |
| ECharts (Apache-2.0) | Free for commercial use, canvas performance, candlestick + markArea/markPoint for SMC overlays. TradingView libraries were not used due to licence terms. |
| PostgreSQL + Alembic | Decimal/NUMERIC, timezone-aware timestamps, multi-user from day one. |
| Fail closed | Unknown backend/risk/broker state locks trading. |

## What is real vs. demo in Phase 0
Real: backend API, auth token, contracts, DB schema + migration (verified on PostgreSQL 17.12), metrics formulas, UI and all interactions, Tauri shell source, scripts.
Demo: all market/account/trade data in the UI (`frontend/src/mocks/data.ts`, backend `services/demo_data.py`), clearly labelled.
Absent by design: broker adapter, order routing, AI calls, Telegram, backtest engine.
