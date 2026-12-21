# Quality Gates

| Gate | Command | Phase 0 result |
|---|---|---|
| Backend lint | `ruff check app tests` | PASS |
| Backend types | `mypy app` | PASS (51 files) |
| Backend tests | `pytest -q` | PASS (see report for count) |
| Migration | `alembic upgrade head` / `downgrade base` on PostgreSQL | PASS (PG 17.12) |
| Frontend types | `npm run typecheck` | PASS |
| Frontend lint | `npm run lint` | PASS |
| Frontend tests | `npm test` (Vitest + Testing Library) | PASS (46) |
| Production build | `npm run build` | PASS |
| Visual/responsive | Playwright screenshots, overflow probe, console-error capture | PASS (0 errors, 0 overflow) |
| Desktop | `cargo test`, `tauri build` | see report (Linux compile attempt; Windows build NOT TESTED) |
| PowerShell scripts | parse check with pwsh 7.4.6 | PASS (parse only) |

Rule: never report a gate as PASS without its command output in `docs/evidence/`.
