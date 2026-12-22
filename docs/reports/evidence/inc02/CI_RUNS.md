# Increments 2 + 3 — CI runs (GitHub Actions, `workflow_dispatch` on `feature/roadmap-completion`)

| Run | Head | backend (ruff, mypy, pytest SQLite, Alembic + pytest PostgreSQL 17) | frontend (typecheck, lint, vitest, build, Playwright with live backend) | windows (pytest, PyInstaller sidecar + smoke, vitest, cargo test, tauri build NSIS+MSI, portable, install + WebView2 smoke) | Conclusion |
|---|---|---|---|---|---|
| [50998009054](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50998009054) | `8f3e28a` (Increment 2 complete) | success — SQLite **274 passed / 30 skipped**; PostgreSQL **30 passed** | success — vitest **57** | success — pytest 274 passed / 30 skipped, vitest 57, cargo 3 passed | **success** |
| [50999713895](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50999713895) | `3437da8` (Increment 3 code) | success — 288 / 32 skipped; PostgreSQL 32 | success — vitest 61 | **failure** — `test_api_ingest_dedupe_freshness_attribution_and_failure_isolation`: the test read the Persian RSS fixture with the Windows default code page (cp1252); fixed in `de96413` (read as UTF-8). Application code unchanged. | failure (test bug) |
| [51000306220](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51000306220) | `de96413` (Increment 3 + fix) | success — SQLite **288 passed / 32 skipped**; PostgreSQL **32 passed** | success — vitest **61** | success — pytest 288 passed / 32 skipped, vitest 61, cargo 3 passed, installer built, installed app smoke-tested | **success** |

The release job is skipped (runs only on `v*` tags; no tag was created). Later commits on this branch that only add
reports/evidence/KNOWN_ISSUES are listed in the Increment 3 report.
