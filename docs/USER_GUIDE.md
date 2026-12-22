# User guide — Gold Trading System 1.1.0-rc.1

**English** · [فارسی](#راهنمای-کاربر-فارسی)

Paper trading only. Live trading is locked and cannot be unlocked from the app, a setting or an environment variable.
Not financial advice.

## Install, upgrade, uninstall
- **Install:** run `Gold Trading System_1.1.0-rc.1_x64-setup.exe` (per-user, no admin rights) or the MSI. Verify the
  SHA-256 against `SHA256SUMS.txt` first. The installers are unsigned: SmartScreen → *More info* → *Run anyway*.
- **Upgrade from 1.0.0:** close the app, back up `%APPDATA%\dev.goldtradingsystem.desktop\gts.db`
  ([BACKUP_RESTORE.md](BACKUP_RESTORE.md)), run the new installer of the same type over the old one. The database
  migrates on first start and keeps your data. There is no in-app downgrade: restore the backup and reinstall 1.0.0.
- **Version:** Settings → About shows the version the backend reports (`1.1.0-rc.1`); "—" means the backend is not
  reachable. The MSI lists itself as `1.1.0.1` (Windows Installer accepts digits only).
- **Uninstall:** Windows Settings → Apps → Gold Trading System. Your data folder in `%APPDATA%` is kept unless you tick
  the delete-data box in the uninstaller; delete it yourself to remove everything.

## Forward testing (page: Forward test)
1. Pick a **strategy version**, a **symbol**, a **timeframe** and a **source**:
   - **LIVE** builds bars from the ticks of a configured market-data provider. No provider is configured by default
     (owner decision), so LIVE cannot start until one is.
   - **REPLAY** walks a stored dataset bar by bar; results are labelled REPLAY and are not forward evidence.
2. The run evaluates only closed bars, records every decision with its time and hashes, and sends entries as **paper**
   orders through the normal risk engine on a dedicated paper account.
3. Stopping and restarting the app never repeats a decision or duplicates an order.
4. The report (win rate, profit factor, expectancy, drawdown, Sharpe / Sortino, costs, slippage, exposure, losing
   streaks) is kept separate from backtests; a comparison view shows both side by side. Small samples carry a warning.

## MT5 (read-only)
- Settings → MT5: terminal path, login, server, symbol mapping / suffix. The password goes to the OS keychain.
- The health panel shows CONNECTED only after the terminal answered with a matching login and server, plus the last
  successful sync. Stale states are re-checked; disconnects and terminal restarts are detected.
- The connector reads account, symbol specs, positions and pending orders. It **never sends, changes or closes an
  order**. A real demo-account test has not been done yet.

## Live Safety Gate (Settings → Security)
- Lists the 14 conditions a future live phase would need (owner approval, broker / account / provider verification,
  verified specs, confirmed risk policy, reconciliation, emergency stop, idempotency, order-state recovery, audit trail,
  secure secrets, explicit live mode, and an included broker adapter).
- The owner can record and revoke an approval; it is audited. **Because no broker adapter is included, the gate always
  reports `LIVE_ADAPTER_NOT_INCLUDED` and stays closed**, whatever else is set.

## Sign-in, sessions and cloud mode
- Desktop: a single local owner by default, protected by a per-launch token. Settings → Security adds users (owner /
  admin / viewer roles), passwords (Argon2id, 10+ characters), optional TOTP MFA, a device / session list with
  revoke, and password change.
- Web panel (`GTS_AUTH_MODE=users`, `GTS_SERVE_UI=true`): sign in with e-mail, password and the MFA code if enabled.
- Cloud mode (`GTS_DEPLOYMENT_MODE=cloud`) turns off the owner token, requires TLS and an explicit CORS allowlist and
  keeps secrets per user. It is documented in [DEPLOYMENT.md](DEPLOYMENT.md) but **nothing is hosted**; hosting is an
  owner decision.

## Risk policy (Risk page)
Values are empty until you set them (they are an owner decision). Once saved: overall / daily / weekly drawdown, loss
limits, max positions, risk per trade, require stop loss, slippage buffer and quote max age apply to every paper order
and every pending fill. A drawdown breach halts new orders until the owner resumes on the Risk page.

---

## راهنمای کاربر (فارسی)

فقط معامله آزمایشی (Paper). معامله واقعی قفل است و از داخل برنامه، تنظیمات یا متغیر محیطی باز نمی‌شود. توصیه مالی نیست.

### نصب، ارتقا و حذف
- **نصب:** `Gold Trading System_1.1.0-rc.1_x64-setup.exe` (بدون نیاز به دسترسی مدیر) یا MSI. ابتدا هش SHA-256 را با
  `SHA256SUMS.txt` مقایسه کنید. نصب‌کننده امضا ندارد: SmartScreen ← *More info* ← *Run anyway*.
- **ارتقا از 1.0.0:** برنامه را ببندید، از `gts.db` نسخه پشتیبان بگیرید و نصب‌کننده هم‌نوع جدید را روی نسخه قبلی اجرا کنید.
  پایگاه داده در اولین اجرا ارتقا می‌یابد و داده‌ها حفظ می‌شوند. بازگشت به نسخه قبل فقط با بازیابی نسخه پشتیبان ممکن است.
- **نسخه:** تنظیمات ← درباره، نسخه گزارش‌شده توسط Backend را نشان می‌دهد؛ «—» یعنی Backend در دسترس نیست. MSI نسخه را `1.1.0.1` نشان می‌دهد.
- **حذف:** تنظیمات ویندوز ← Apps. پوشه داده در `%APPDATA%` حفظ می‌شود مگر گزینه حذف داده را انتخاب کنید.

### Forward Testing
نسخه استراتژی، نماد، تایم‌فریم و منبع را انتخاب کنید. حالت **LIVE** به Provider داده پیکربندی‌شده نیاز دارد (به‌طور پیش‌فرض
هیچ Provider فعال نیست). حالت **REPLAY** داده ذخیره‌شده را کندل به کندل اجرا می‌کند و برچسب REPLAY دارد. فقط کندل‌های بسته
ارزیابی می‌شوند، هر تصمیم با زمان و هش ثبت می‌شود و ورودها به‌صورت سفارش آزمایشی از موتور ریسک عبور می‌کنند. Restart باعث
تکرار سیگنال یا سفارش تکراری نمی‌شود. گزارش Forward از بک‌تست جدا است و برای تعداد معامله کم هشدار آماری دارد.

### MT5 (فقط‌خواندنی)
تنظیمات ← MT5. وضعیت CONNECTED فقط پس از پاسخ معتبر ترمینال با Login و Server مطابق نمایش داده می‌شود. اتصال فقط حساب،
مشخصات نماد، موقعیت‌ها و سفارش‌های معلق را می‌خواند و **هرگز سفارشی ارسال، اصلاح یا بسته نمی‌کند**. آزمایش با حساب دمو واقعی هنوز انجام نشده است.

### Live Safety Gate
تنظیمات ← امنیت. چهارده شرط لازم برای فاز معاملات واقعی آینده نمایش داده می‌شود و تأیید مالک ثبت و قابل لغو است. چون
Adapter بروکر وجود ندارد، وضعیت همیشه `LIVE_ADAPTER_NOT_INCLUDED` و دروازه بسته است.

### ورود کاربران و حالت Cloud
تنظیمات ← امنیت: افزودن کاربر و نقش، رمز Argon2id، MFA اختیاری، فهرست Sessionها و لغو آن‌ها. پنل وب با ایمیل و رمز (و کد MFA)
وارد می‌شود. حالت Cloud توکن مالک را غیرفعال و TLS را اجباری می‌کند؛ مستندات در `DEPLOYMENT.md` است اما **هیچ استقرار
عمومی انجام نشده** و انتخاب میزبان با مالک است.

### سیاست ریسک
مقادیر تا زمان تعیین توسط مالک خالی‌اند. پس از ذخیره، Drawdown کلی/روزانه/هفتگی، حدود زیان، حداکثر موقعیت، ریسک هر معامله،
الزام Stop Loss، Slippage و حداکثر عمر قیمت روی هر سفارش و هر Fill معلق اعمال می‌شود. عبور از Drawdown معاملات جدید را تا
ادامه با تأیید مالک متوقف می‌کند.
