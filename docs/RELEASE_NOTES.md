# Gold Trading System 1.1.0-rc.1 (release candidate — not released, not tagged)

**English** · [فارسی](#فارسی)

Release candidate built from `feature/roadmap-completion` for the owner's review. **No tag and no GitHub release exist
for it** until the owner approves. **Paper trading only — live trading is locked (`LIVE_ADAPTER_NOT_INCLUDED`); no
real broker order can be sent. Not financial advice.**

## Downloads (CI artifact `windows-installers`)
- `Gold Trading System_1.1.0-rc.1_x64-setup.exe` — per-user NSIS installer (recommended)
- `Gold Trading System_1.1.0-rc.1_x64_en-US.msi` — MSI (its internal ProductVersion is `1.1.0.1`: Windows Installer accepts digits only)
- `GoldTradingSystem_1.1.0-rc.1_x64_portable.zip` — portable (keep `gts-backend\` next to the exe)
- `SHA256SUMS.txt` — verify every file before running it. Installers are **unsigned** (code signing is an owner
  decision): SmartScreen → *More info* → *Run anyway*.
- SBOMs (CycloneDX) and license inventories: CI artifacts `backend-sbom`, `frontend-sbom`, `windows-sbom`.

## Upgrade from 1.0.0
1. Close the app. Back up `%APPDATA%\dev.goldtradingsystem.desktop\gts.db` (see `docs/BACKUP_RESTORE.md`).
2. Run the new setup.exe over the old install. On first start the database migrates `0005` → `0013` in place; your
   strategies, datasets, specs, paper accounts and orders are kept (tested in CI from a real v1.0.0 database and by
   installing the RC over the v1.0.0 installer on the Windows runner).
3. Downgrade is not supported by the app; restore the backup and reinstall 1.0.0 if needed.
- The MSI and NSIS installers are different products; upgrade with the same installer type you used before.

## What is new
- **Risk engine:** real equity (unrealized P&L, FX, valid quotes only), persisted drawdown with halt and owner resume,
  per-position risk and margin, volume limits, pending-order re-validation, concurrency-safe idempotency.
- **Market data:** provider architecture with health, failover, provenance and quality; Iranian units. No provider is
  configured — choose one in Settings (owner decision).
- **News & calendar:** FOMC dates out of the box; official BLS/BEA/IRNA sources can be enabled; chart event markers.
- **Chart:** ten persisted drawing tools; SMC overlays on closed candles (heuristic, not signals).
- **Strategy Builder:** working node-graph canvas with a safe deterministic compiler; Pine 1.1; MQL5 static analysis.
- **Forward testing:** new page; LIVE (provider ticks) or REPLAY (stored data), restart-safe, separate report.
- **MT5:** hardened read-only connector with a health panel. Read-only; never sends orders.
- **Live readiness:** Live Safety Gate checklist and owner-approval workflow. Live remains locked.
- **Security:** Argon2id, sessions, MFA (TOTP), rate limits, web-panel sign-in, cloud mode hardening (not deployed).
- **Release:** one version everywhere, hash-locked Python dependencies, dependency and license audits, SBOMs.

## Known limitations (full list: `KNOWN_ISSUES.md`)
- Nothing was tested on a real user PC, a real GPU (Liquid Glass / WebGPU), a broker, a data/news provider or an MT5
  terminal. Windows behaviour is verified on the GitHub Actions runner only (CI-VERIFIED).
- No project license chosen; unsigned installers; no cloud deployment.
- ECharts advisory GHSA-fgmj-fm8m-jvvx (Lines-series tooltip XSS): fixed by upgrading to echarts 6.1.0; no audit
  exception is used.
- The MSI ProductVersion `1.1.0.1` is a proposal pending the owner's decision.

---

## فارسی

# Gold Trading System نسخه 1.1.0-rc.1 (پیش‌انتشار آزمایشی — منتشر نشده، بدون Tag)

این نسخه نامزد انتشار (Release Candidate) از شاخه `feature/roadmap-completion` برای بازبینی مالک ساخته شده است.
**تا تأیید مالک هیچ Tag یا Release در GitHub ساخته نمی‌شود.** **فقط معامله آزمایشی (Paper) — معامله واقعی قفل است
(`LIVE_ADAPTER_NOT_INCLUDED`) و هیچ سفارش واقعی به بروکر ارسال نمی‌شود. توصیه مالی نیست.**

## فایل‌ها (Artifact با نام `windows-installers` در CI)
- `Gold Trading System_1.1.0-rc.1_x64-setup.exe` — نصب‌کننده NSIS برای کاربر جاری (پیشنهادی)
- `Gold Trading System_1.1.0-rc.1_x64_en-US.msi` — نصب‌کننده MSI (نسخه داخلی آن `1.1.0.1` است؛ Windows Installer فقط نسخه عددی می‌پذیرد)
- `GoldTradingSystem_1.1.0-rc.1_x64_portable.zip` — نسخه قابل‌حمل (پوشه `gts-backend\` کنار فایل اجرایی بماند)
- `SHA256SUMS.txt` — پیش از اجرا هش هر فایل را بررسی کنید. نصب‌کننده‌ها **امضای دیجیتال ندارند** (تصمیم مالک):
  SmartScreen ← *More info* ← *Run anyway*.
- SBOM (CycloneDX) و فهرست مجوز وابستگی‌ها در Artifactهای CI.

## ارتقا از نسخه 1.0.0
1. برنامه را ببندید و از `%APPDATA%\dev.goldtradingsystem.desktop\gts.db` نسخه پشتیبان بگیرید (`docs/BACKUP_RESTORE.md`).
2. نصب‌کننده جدید را روی نسخه قبلی اجرا کنید. در اولین اجرا پایگاه داده از `0005` به `0013` ارتقا می‌یابد و
   استراتژی‌ها، داده‌ها، مشخصات قرارداد، حساب‌های آزمایشی و سفارش‌ها حفظ می‌شوند (در CI با پایگاه داده واقعی نسخه
   1.0.0 و نصب RC روی نصب‌کننده 1.0.0 آزمایش شده است).
3. بازگشت به نسخه قبل پشتیبانی نمی‌شود؛ در صورت نیاز نسخه پشتیبان را بازیابی و 1.0.0 را دوباره نصب کنید.

## تغییرات اصلی
- **موتور ریسک:** Equity واقعی (سود/زیان باز، تبدیل ارز، فقط قیمت معتبر)، Drawdown ماندگار با توقف و ادامه با تأیید
  مالک، ریسک و مارجین هر موقعیت با مشخصات خودش، محدودیت حجم، کنترل دوباره سفارش معلق، Idempotency ایمن در هم‌زمانی.
- **داده بازار:** معماری چندمنبعی با سلامت، Failover، منشأ و کیفیت داده؛ واحدهای ایرانی. هیچ Provider پیکربندی نشده است.
- **اخبار و تقویم:** تاریخ‌های FOMC؛ منابع رسمی BLS/BEA/ایرنا قابل فعال‌سازی؛ نشانگر رویداد روی نمودار.
- **نمودار:** ده ابزار رسم ذخیره‌شونده در پایگاه داده؛ تشخیصگرهای SMC فقط روی کندل بسته (تحلیلی، نه سیگنال قطعی).
- **Strategy Builder:** Canvas گرافی واقعی با کامپایلر ایمن و قطعی؛ Pine 1.1؛ تحلیل ایستای MQL5.
- **Forward Testing:** صفحه جدید با حالت LIVE و REPLAY، مقاوم در برابر Restart، گزارش جداگانه.
- **MT5:** اتصال فقط‌خواندنی مقاوم‌شده با پنل سلامت؛ هرگز سفارش ارسال نمی‌کند.
- **آمادگی Live:** چک‌لیست Live Safety Gate و فرآیند تأیید مالک؛ Live همچنان قفل است.
- **امنیت:** Argon2id، مدیریت Session، MFA، محدودیت ورود، ورود در پنل وب، سخت‌سازی حالت Cloud (بدون استقرار عمومی).
- **انتشار:** نسخه یکسان در همه اجزا، قفل هش‌دار وابستگی‌های Python، ممیزی وابستگی و مجوز، SBOM.

## محدودیت‌های شناخته‌شده (فهرست کامل: `KNOWN_ISSUES.md`)
- هیچ بخشی روی رایانه واقعی کاربر، GPU واقعی (Liquid Glass / WebGPU)، بروکر، تأمین‌کننده داده یا اخبار، یا ترمینال MT5
  آزمایش نشده است. رفتار ویندوز فقط روی Runner گیت‌هاب تأیید شده است (CI-VERIFIED).
- License پروژه انتخاب نشده، نصب‌کننده‌ها امضا ندارند و استقرار Cloud انجام نشده است (همه تصمیم مالک).
