# Increment 1 — CI runs (GitHub Actions, `workflow_dispatch` on `feature/roadmap-completion`)

| Run | Head | backend (ruff, mypy, pytest SQLite, Alembic + pytest PostgreSQL 17) | frontend (typecheck, lint, vitest, build, Playwright with live backend) | windows (pytest, PyInstaller sidecar + smoke, vitest, cargo test, tauri build NSIS+MSI, portable, install + WebView2 smoke) | Conclusion |
|---|---|---|---|---|---|
| [50991761980](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50991761980) | `ca2edac` (engine + tests, before calculator fix and UI) | success — SQLite 252 passed / 27 skipped; PostgreSQL 27 passed | success — vitest 52 | success — pytest 252 passed / 27 skipped, vitest 52, cargo 3 passed | **success** |
| [50993132053](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50993132053) | `19c0277` (all Increment 1 code + report) | success — SQLite **253 passed / 27 skipped**; PostgreSQL **27 passed** | success — vitest **54** | success — pytest 253 passed / 27 skipped, vitest 54, cargo 3 passed, installer built, installed app smoke-tested | **success** |

The release job is skipped (runs only on `v*` tags; no tag was created).
