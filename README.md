# Gold Trading System

A desktop workstation for **gold trading research, backtesting and paper trading** — global gold (XAU/USD) and the
Iranian gold market (coins, gram/mesghal units). Windows desktop app (Tauri 2 + WebView2) with a bundled local Python
backend; the same UI can also run as a local web panel.

Current version: **1.1.0-rc.1** (release candidate on `feature/roadmap-completion`, not tagged or released; see
[CHANGELOG.md](CHANGELOG.md)). Latest published pre-release: v1.0.0.

> **Live trading is locked in this version.** There is no live order adapter: no real broker order can be sent.
> Orders placed in the app are **paper** (simulated fills) only. This software is **not financial advice**.

| Layer | Tech | Folder |
|---|---|---|
| Desktop shell | Tauri 2 + Rust (WebView2) | `desktop/` |
| UI | React 19, TypeScript, Vite, Tailwind, ECharts, Liquid Glass (WebGPU, CSS fallback) | `frontend/` |
| Backend (sidecar) | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic; SQLite in the desktop app, PostgreSQL for dev/server | `backend/` |
| Contracts | JSON Schema exported from Pydantic | `shared/schemas/` |

## What it does (1.1.0-rc.1)
- **Data:** import historical candles from CSV (with the source's time zone), validation (gaps, timeframe, flat bars), a clearly labelled DEMO dataset; manual quotes per instrument. Every dataset/quote carries its data class (`DEMO`, `FIXTURE`, `REAL`, `MANUAL`).
- **Strategies:** templates, Rule Builder (entry/exit groups, trailing stop, time exit), versioning and history, partial Pine Script → DSL converter.
- **Backtest lab:** candle-model engine (spread, commission, swap, stop-out, trailing/time exits), Monte Carlo (bootstrap/compounding), walk-forward with stored, reproducible results (data/config/result hashes).
- **Paper trading:** paper accounts, idempotent paper orders (market/limit/stop, SL/TP), risk-policy gate, emergency stop, reconciliation, ledger, deposits/withdrawals records.
- **Contract specs:** per-profile specs with USER_VERIFIED / PROVIDER_VERIFIED states, explicit FX conversion, position-size calculator.
- **AI center:** OpenRouter / Groq gateway (retry, circuit breaker, fallback, usage). AI output never reaches the order path.
- **Notifications:** in-app + optional Telegram bot.
- **Analytics, audit log, system health,** Persian (RTL) and English, dark and light themes.
- **Risk engine (1.1):** equity from valid quotes only, persisted drawdown (daily / weekly / overall) with halt and owner resume, per-position risk, margin and volume limits, pending-order re-validation.
- **Market data & news (1.1):** provider architecture (health, failover, provenance, quality) and Iranian units; FOMC dates, optional official BLS / BEA / IRNA sources. **No provider is configured by default** (`NOT_CONFIGURED`).
- **Chart & builder (1.1):** ten persisted drawing tools, SMC overlays on closed candles (heuristic), node-graph strategy canvas with a safe compiler, MQL5 static analysis.
- **Forward testing (1.1):** runs a strategy version on new data (LIVE provider ticks or REPLAY of a stored dataset), records every decision, paper orders through the risk engine, separate report with low-sample warnings.
- **MT5 (read-only):** hardened connector with a health panel. It never sends, changes or closes orders.
- **Live Safety Gate:** a 14-check list and an owner-approval workflow prepare a future live phase; with no broker adapter the gate always says `LIVE_ADAPTER_NOT_INCLUDED`.
- **Sign-in & cloud mode:** users with Argon2id passwords, sessions, optional TOTP MFA, web-panel sign-in; a Docker/Caddy production stack exists but nothing is deployed.

## Install (Windows 10/11 x64)
Download from the GitHub release:
- `Gold Trading System_<ver>_x64-setup.exe` — per-user NSIS installer (recommended), or
- `Gold Trading System_<ver>_x64_en-US.msi`, or
- `GoldTradingSystem_<ver>_x64_portable.zip` — unzip anywhere and run `GoldTradingSystem.exe` (keep the `gts-backend` folder next to it).

The installers are **not code-signed**. Windows SmartScreen will warn: click **More info → Run anyway**. Check the
SHA-256 from `SHA256SUMS.txt` on the release before running. WebView2 Runtime is required (preinstalled on Windows 11;
the installer bootstraps it on Windows 10).

**Upgrading from 1.0.0:** back up `gts.db` (see [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md)), then run the new
setup.exe over the old install; the database migrates on first start and keeps your data. Use the same installer type
(NSIS or MSI) as before. The MSI shows version `1.1.0.1` for 1.1.0-rc.1 (Windows Installer needs digits only).
User guide: [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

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
Manual equivalents: `cd backend; pip install --require-hashes -r requirements-dev.lock; alembic upgrade head; python gts_server.py` and
`cd frontend; npm ci; npm run dev`. CI (`.github/workflows/ci.yml`) runs backend tests on PostgreSQL and SQLite,
frontend lint/tests/build, the Windows build, a silent install, a launch of the installed app and a WebView2 smoke test,
an upgrade from the published v1.0.0 installer, an uninstall test, dependency audits (pip-audit, npm audit gate), SBOMs
and license inventories. CI runs on `workflow_dispatch`, pushes to `main`, `v*` tags and pull requests.

**Python version:** 3.12 everywhere (CI, the PyInstaller sidecar and local development). Python dependencies are pinned
with SHA-256 hashes in `backend/requirements.lock` (app / sidecar) and `backend/requirements-dev.lock` (adds test tools
and PyInstaller); regenerate with `uv pip compile requirements.txt --universal --generate-hashes --python-version 3.12 -o
requirements.lock` (see the header of each lock). `requirements.txt` keeps the loose ranges.

## Configuration
All runtime configuration is done **in the app** (Settings). Secrets (API keys, tokens, passwords) are stored in the
Windows Credential Manager via the OS keychain — never in the database or in files.

| What | Where | Notes |
|---|---|---|
| MetaTrader 5 (read-only) | Settings → MT5 (connection + health panel) | Needs the MT5 terminal installed on the same Windows machine and the `MetaTrader5` Python package; account login/server. Reads account/positions/quotes only. |
| Market data | Data page (CSV import), Markets (manual quotes + provider status), provider API key in Settings | Provider adapters (OANDA, Twelve Data, Navasan) need the owner's choice and key; until then they report `NOT_CONFIGURED` and no market-data request is made. |
| News & calendar | News page → Sources | FOMC dates built in (MANUAL); BLS / BEA / IRNA official sources off until enabled; FMP needs a key. |
| AI | Settings → AI | OpenRouter and/or Groq API key, model, provider order. |
| Telegram | Settings → Telegram | Bot token + chat ID; "Send test" button. |
| Risk policy | Risk page | Daily/weekly/overall drawdown, loss limits, max positions, risk per trade, leverage, require stop loss, slippage buffer, quote max age. Empty by default (values are an owner decision). Once saved, every paper order and pending fill is checked against them; a drawdown breach halts new orders until the owner resumes. |
| Sign-in / sessions / MFA | Settings → Security | Local multi-user mode and web panel; cloud mode (`GTS_DEPLOYMENT_MODE=cloud`) disables the owner token and requires TLS — see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/SECURITY.md](docs/SECURITY.md). |
| Backend env (dev/server) | `GTS_*` environment variables or `backend/.env` (see `.env.example`) | e.g. `GTS_DATABASE_URL`, `GTS_API_PORT`, `GTS_LOCAL_API_TOKEN`, `GTS_AUTH_MODE=users` + `GTS_SERVE_UI=true` for the local web panel. `GTS_TRADING_ENABLED=true` is rejected at startup. |

## Status, limits and disclaimers
- Paper trading only. Live order sending is locked in code and by configuration; no environment flag unlocks it. Enabling it is a future phase and requires a broker adapter for the owner's chosen broker, demo tests, a confirmed risk policy, every Live Safety Gate check and the owner's explicit approval.
- Nothing has been tested on a real user PC, a real GPU (Liquid Glass / WebGPU), a broker, a market-data / news provider or an MT5 terminal; Windows behaviour is verified on the GitHub Actions runner only.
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

نسخه فعلی: **1.1.0-rc.1** (نامزد انتشار در شاخه `feature/roadmap-completion`؛ بدون Tag و Release تا تأیید مالک).

> **معاملات واقعی در این نسخه قفل است.** هیچ مسیر ارسال سفارش واقعی به بروکر وجود ندارد و همه سفارش‌ها **کاغذی**
> (شبیه‌سازی‌شده) هستند. این نرم‌افزار **توصیه مالی نیست**.

### نصب (ویندوز ۱۰/۱۱، ۶۴ بیتی)
از صفحه Release یکی از این‌ها را دانلود کنید:
- `Gold Trading System_<ver>_x64-setup.exe` (نصب‌کننده پیشنهادی)، یا
- فایل `.msi`، یا
- نسخه پرتابل `GoldTradingSystem_<ver>_x64_portable.zip`: از حالت فشرده خارج کنید و `GoldTradingSystem.exe` را اجرا کنید (پوشه `gts-backend` باید کنار آن بماند).

نصب‌کننده‌ها **امضای دیجیتال ندارند**؛ ویندوز (SmartScreen) هشدار می‌دهد: روی **More info** و سپس **Run anyway** بزنید.
قبل از اجرا، SHA-256 فایل را با `SHA256SUMS.txt` مقایسه کنید. داده‌ها و لاگ‌ها در
`%APPDATA%\dev.goldtradingsystem.desktop\` ذخیره می‌شوند و Backend فقط روی 127.0.0.1 با توکن یک‌بارمصرف هر اجرا گوش می‌دهد.

**ارتقا از 1.0.0:** ابتدا از `gts.db` نسخه پشتیبان بگیرید، سپس نصب‌کننده جدید را روی نسخه قبلی اجرا کنید؛ پایگاه داده
در اولین اجرا ارتقا می‌یابد و داده‌ها حفظ می‌شوند. راهنمای کاربر: `docs/USER_GUIDE.md`.

### قابلیت‌های جدید 1.1
- **Forward Testing:** اجرای نسخه استراتژی روی داده جدید (LIVE از Provider یا REPLAY از داده ذخیره‌شده) با ثبت هر تصمیم و گزارش جداگانه.
- **MT5 فقط‌خواندنی:** پنل سلامت اتصال؛ هرگز سفارش ارسال یا تغییر نمی‌دهد.
- **Live Safety Gate:** چک‌لیست ۱۴ شرطی و فرآیند تأیید مالک؛ بدون Adapter بروکر وضعیت همیشه `LIVE_ADAPTER_NOT_INCLUDED` است.
- **ورود کاربران:** رمز Argon2id، مدیریت Session، MFA اختیاری و ورود در پنل وب؛ حالت Cloud آماده است اما هیچ استقرار عمومی انجام نشده.
- **داده و اخبار:** معماری چندمنبعی؛ هیچ Provider به‌طور پیش‌فرض پیکربندی نشده است (تصمیم مالک).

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
