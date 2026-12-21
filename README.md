# Gold Trading System — Phase 0

Personal professional gold trading workstation (XAU/USD + Iranian gold market), designed to grow into a
multi-market, multi-user platform. **Phase 0 = design + foundation only. No broker connection, no orders.**

| Layer | Tech | Folder |
|---|---|---|
| Desktop shell | Tauri 2 + Rust | `desktop/` |
| UI (desktop + web) | React 19, TypeScript, Vite, Tailwind, ECharts, Liquid Glass | `frontend/` |
| Backend | Python, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic | `backend/` |
| Database | PostgreSQL (Docker Compose for dev) | `docker-compose.yml` |
| Contracts | JSON Schema exported from Pydantic | `shared/schemas/` |

## Quick start (Windows, PowerShell)
```powershell
./scripts/doctor.ps1   # check toolchain
./scripts/setup.ps1    # install deps
./scripts/dev.ps1      # backend + web UI (add -Desktop for Tauri window)
./scripts/test.ps1     # all tests
./scripts/build.ps1    # Windows installer (unsigned)
```

See `docs/` and `docs/PHASE_0_COMPLETION_REPORT.md`.

## راهنمای فارسی
این مخزن فاز صفر «سامانه معاملاتی طلا» است: رابط کاربری کامل نمایشی، زیرساخت Backend و قراردادهای داده.
در این فاز هیچ اتصال به بروکر و هیچ مسیر ارسال سفارش وجود ندارد. تمام داده‌ها نمایشی (DEMO) هستند.
