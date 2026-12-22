# Gold Trading System

A desktop workstation for **gold trading research, backtesting and paper trading** — global gold (XAU/USD) and the
Iranian gold market (coins, gram/mesghal units). Windows desktop app (Tauri 2 + WebView2) with a bundled local Python
backend; the same UI can also run as a local web panel.

> **Live trading is locked in this version.** There is no live order adapter: no real broker order can be sent.
> Orders placed in the app are **paper** (simulated fills) only. This software is **not financial advice**.

| Layer | Tech | Folder |
|---|---|---|
| Desktop shell | Tauri 2 + Rust (WebView2) | `desktop/` |
| UI | React 19, TypeScript, Vite, Tailwind, ECharts, Liquid Glass (WebGPU, CSS fallback) | `frontend/` |
| Backend (sidecar) | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic; SQLite in the desktop app, PostgreSQL for dev/server | `backend/` |
| Contracts | JSON Schema exported from Pydantic | `shared/schemas/` |

## What it does (v1.0)
- **Data:** import historical candles from CSV (with the source's time zone), validation (gaps, timeframe, flat bars), a clearly labelled DEMO dataset; manual quotes per instrument. Every dataset/quote carries its data class (`DEMO`, `FIXTURE`, `REAL`, `MANUAL`).
- **Strategies:** templates, Rule Builder (entry/exit groups, trailing stop, time exit), versioning and history, partial Pine Script → DSL converter.
- **Backtest lab:** candle-model engine (spread, commission, swap, stop-out, trailing/time exits), Monte Carlo (bootstrap/compounding), walk-forward with stored, reproducible results (data/config/result hashes).
- **Paper trading:** paper accounts, idempotent paper orders (market/limit/stop, SL/TP), risk-policy gate, emergency stop, reconciliation, ledger, deposits/withdrawals records.
- **Contract specs:** per-profile specs with USER_VERIFIED / PROVIDER_VERIFIED states, explicit FX conversion, position-size calculator.
- **AI center:** OpenRouter / Groq gateway (retry, circuit breaker, fallback, usage). AI output never reaches the order path.
- **Notifications:** in-app + optional Telegram bot.
- **Analytics, audit log, system health,** Persian (RTL) and English, dark and light themes.

## Install (Windows 10/11 x64)
Download from the GitHub release:
- `Gold Trading System_<ver>_x64-setup.exe` — per-user NSIS installer (recommended), or
- `Gold Trading System_<ver>_x64_en-US.msi`, or
- `GoldTradingSystem_<ver>_x64_portable.zip` — unzip anywhere and run `gold-trading-system.exe` (keep the `gts-backend` folder next to it).

The installers are **not code-signed**. Windows SmartScreen will warn: click **More info → Run anyway**. Check the
SHA-256 from `SHA256SUMS.txt` on the release before running. WebView2 Runtime is required (preinstalled on Windows 11;
the installer bootstraps it on Windows 10).

App data (SQLite database, logs) lives in `%APPDATA%\dev.goldtradingsystem.desktop\`. The app starts its backend on a
free loopback port (127.0.0.1, 8765 preferred) with a per-launch token; nothing listens on the network.

## Development
Requirements: Node 22+, Python 3.12, Rust stable (for the desktop shell), optionally Docker for PostgreSQL.
```powershell
./scripts/doctor.ps1   # check toolchain
./scripts/setup.ps1    # install deps (backend venv, frontend, desktop)
./scripts/dev.ps1      # backend + web UI on http://127.0.0.1:5173 (add -Desktop for the Tauri window)
./scripts/test.ps1     # backend (pytest), frontend (vitest), desktop (cargo test)
./scripts/build.ps1    # Windows installer (unsigned)
```
Manual equivalents: `cd backend; pip install -r requirements-dev.txt; alembic upgrade head; python gts_server.py` and
`cd frontend; npm ci; npm run dev`. CI (`.github/workflows/ci.yml`) runs backend tests on PostgreSQL and SQLite,
frontend lint/tests/build, the Windows build, a silent install, a launch of the installed app and a WebView2 smoke test.

## Configuration
All runtime configuration is done **in the app** (Settings). Secrets (API keys, tokens, passwords) are stored in the
Windows Credential Manager via the OS keychain — never in the database or in files.

| What | Where | Notes |
|---|---|---|
| MetaTrader 5 (read-only) | Settings → Connectors → MT5 | Needs the MT5 terminal installed on the same Windows machine and the `MetaTrader5` Python package; account login/server. Reads account/positions/quotes only. |
| Market data | Data page (CSV import), Markets (manual quotes) | No live data provider is bundled. Quotes without a manual entry are synthetic and labelled DEMO. |
| AI | Settings → AI | OpenRouter and/or Groq API key, model, provider order. |
| Telegram | Settings → Telegram | Bot token + chat ID; "Send test" button. |
| Risk policy | Risk page | Daily/weekly loss limits, max positions, risk per trade, leverage, consecutive losses. Empty by default. Without saved limits paper orders are allowed (with a note) and live would be refused; once saved, every paper order is checked against them. |
| Backend env (dev/server) | `GTS_*` environment variables or `backend/.env` (see `.env.example`) | e.g. `GTS_DATABASE_URL`, `GTS_API_PORT`, `GTS_LOCAL_API_TOKEN`, `GTS_AUTH_MODE=users` + `GTS_SERVE_UI=true` for the local web panel. `GTS_TRADING_ENABLED=true` is rejected at startup. |

## Status, limits and disclaimers
- Paper trading only. Live order sending is locked in code and by configuration; enabling it is a future phase and requires a broker adapter, owner-confirmed risk policy and a code-signing decision.
- Backtest and paper results are simulations; they do not predict real results. Below ~100 trades no metric is statistically meaningful.
- Not financial advice. You are responsible for any trading decision.
- See [KNOWN_ISSUES.md](KNOWN_ISSUES.md), [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md).

## License
The owner has **not chosen a license yet**; there is no LICENSE file. Until one is added, all rights are reserved by
the owner — the public source may be read but not reused or redistributed without permission.

---

## راهنمای فارسی

**سامانه معاملاتی طلا** یک ایستگاه کاری دسکتاپ برای **پژوهش، بک‌تست و معامله کاغذی** طلا است: طلای جهانی (XAU/USD) و
بازار طلای ایران (سکه، گرم و مثقال). نسخه ویندوز (Tauri 2 و WebView2) همراه با Backend محلی پایتون؛ همین رابط کاربری
به‌صورت پنل وب محلی هم اجرا می‌شود.

> **معاملات واقعی در این نسخه قفل است.** هیچ مسیر ارسال سفارش واقعی به بروکر وجود ندارد و همه سفارش‌ها **کاغذی**
> (شبیه‌سازی‌شده) هستند. این نرم‌افزار **توصیه مالی نیست**.

### نصب (ویندوز ۱۰/۱۱، ۶۴ بیتی)
از صفحه Release یکی از این‌ها را دانلود کنید:
- `Gold Trading System_<ver>_x64-setup.exe` (نصب‌کننده پیشنهادی)، یا
- فایل `.msi`، یا
- نسخه پرتابل `GoldTradingSystem_<ver>_x64_portable.zip`: از حالت فشرده خارج کنید و `gold-trading-system.exe` را اجرا کنید (پوشه `gts-backend` باید کنار آن بماند).

نصب‌کننده‌ها **امضای دیجیتال ندارند**؛ ویندوز (SmartScreen) هشدار می‌دهد: روی **More info** و سپس **Run anyway** بزنید.
قبل از اجرا، SHA-256 فایل را با `SHA256SUMS.txt` مقایسه کنید. داده‌ها و لاگ‌ها در
`%APPDATA%\dev.goldtradingsystem.desktop\` ذخیره می‌شوند و Backend فقط روی 127.0.0.1 با توکن یک‌بارمصرف هر اجرا گوش می‌دهد.

### پیکربندی
همه تنظیمات داخل برنامه (صفحه تنظیمات) انجام می‌شود و کلیدها و رمزها در Credential Manager ویندوز ذخیره می‌شوند، نه در فایل یا پایگاه داده.
- **MT5 (فقط‌خواندنی):** تنظیمات ← اتصال‌ها؛ ترمینال MetaTrader 5 باید روی همان ویندوز نصب باشد.
- **داده بازار:** ورود CSV در صفحه داده و ثبت قیمت دستی در صفحه بازارها. منبع داده زنده همراه برنامه نیست؛ قیمت‌های بدون ورود دستی نمایشی‌اند و برچسب DEMO دارند.
- **هوش مصنوعی:** کلید OpenRouter و/یا Groq در تنظیمات ← AI.
- **تلگرام:** توکن ربات و Chat ID در تنظیمات ← تلگرام، با دکمه ارسال آزمایشی.
- **ریسک:** صفحه ریسک؛ حدود به‌طور پیش‌فرض خالی‌اند؛ بدون حدود ذخیره‌شده سفارش کاغذی با یک یادداشت پذیرفته می‌شود و پس از ذخیره، هر سفارش کاغذی با آن‌ها بررسی می‌شود.

### توسعه
Node 22+، Python 3.12 و Rust لازم است؛ اسکریپت‌های `scripts/doctor.ps1`، `setup.ps1`، `dev.ps1`، `test.ps1` و `build.ps1` را ببینید.

### سلب مسئولیت و مجوز
نتایج بک‌تست و معامله کاغذی شبیه‌سازی‌اند و نتیجه واقعی را پیش‌بینی نمی‌کنند. این نرم‌افزار توصیه مالی نیست.
مالک هنوز **مجوزی (License) انتخاب نکرده است** و فایل LICENSE وجود ندارد؛ تا آن زمان همه حقوق برای مالک محفوظ است.
فهرست مشکلات شناخته‌شده در `KNOWN_ISSUES.md` و وضعیت فازها در `docs/ROADMAP.md` آمده است.
