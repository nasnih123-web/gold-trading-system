import { chromium } from "playwright";
const OUT = process.argv[2]; const lang = process.argv[3] ?? "en"; const en = lang === "en";
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
await ctx.addInitScript((p) => localStorage.setItem("gts.prefs.v1", JSON.stringify(p)), { lang, theme: "dark", onboarded: true, glass: "auto", motion: "reduced" });
const page = await ctx.newPage(); const errs = []; const out = {};
page.on("pageerror", (e) => errs.push(String(e))); page.on("console", (m) => m.type() === "error" && errs.push(m.text()));
const t = (a, b2) => (en ? a : b2);
// Test-fixture values typed by the "owner" (not broker facts)
const SPEC = [["Contract size (units / lot)", "اندازه قرارداد (واحد/لات)", "100"], ["Tick size", "اندازه تیک", "0.01"], ["Tick value (per 1 lot, account currency)", "ارزش تیک (هر لات، ارز حساب)", "1"],
  ["Minimum volume", "حداقل حجم", "0.01"], ["Volume step", "گام حجم", "0.01"], ["Maximum volume", "حداکثر حجم", "50"], ["Leverage (1:x)", "اهرم (۱:x)", "100"],
  ["Typical spread (price units)", "اسپرد معمول (واحد قیمت)", "0.3"], ["Commission per lot per side", "کمیسیون هر لات هر طرف", "3.5"]];
await page.goto("http://127.0.0.1:4173/#/risk"); await page.waitForTimeout(2000);
// 1) calculator before any spec -> INCOMPLETE_SPEC
const calcFill = async (eq) => { await page.getByLabel(t("Account equity", "موجودی حساب")).fill(eq); await page.getByLabel(t("Risk %", "٪ ریسک"), { exact: true }).fill("1");
  await page.getByLabel(t("Entry price", "قیمت ورود")).fill("2650"); await page.getByLabel(t("Stop-loss price", "قیمت حد ضرر")).fill("2640");
  await page.getByRole("button", { name: t("Calculate", "محاسبه") }).click(); await page.waitForTimeout(700); };
await calcFill("10000"); out.beforeSpec = await page.getByText("INCOMPLETE_SPEC").count();
for (const [e, f, v] of SPEC) await page.getByLabel(t(e, f), { exact: true }).fill(v);
await page.getByRole("button", { name: t("Save specification", "ذخیره مشخصات") }).click(); await page.waitForTimeout(900);
await calcFill("10000");
out.okVolume = await page.locator("text=0.09").count(); out.unverifiedBadge = await page.getByText("UNVERIFIED").count();
await page.screenshot({ path: `${OUT}/p1c-${lang}-spec-calc-unverified.png`, fullPage: false });
await calcFill("500"); out.belowMin = await page.getByText("BELOW_MIN_VOLUME").count();
await page.getByLabel(t("Where you checked these values", "منبع بررسی این مقادیر")).fill("E2E fixture (not a broker)");
await page.locator('input[type="checkbox"]').last().check();
await page.getByRole("button", { name: t("Save specification", "ذخیره مشخصات") }).click(); await page.waitForTimeout(900);
out.verified = await page.locator("text=VERIFIED").count();
await page.getByText(t("Contract specification", "مشخصات قرارداد"), { exact: true }).scrollIntoViewIfNeeded();
await page.screenshot({ path: `${OUT}/p1c-${lang}-spec-verified.png` });
// 2) backtest with saved spec, % risk
await page.goto("http://127.0.0.1:4173/#/backtest"); await page.waitForTimeout(1800);
await page.getByLabel(t("Starting capital ($)", "سرمایه اولیه ($)")).fill("10000");
await page.getByText(t("Use my saved contract specification", "استفاده از مشخصات قرارداد ذخیره‌شده")).click(); await page.waitForTimeout(600);
await page.getByRole("radio", { name: t("% risk per trade", "٪ ریسک هر معامله") }).click();
await page.getByRole("button", { name: en ? /Run backtest/ : /اجرای بک‌تست/ }).click();
await page.waitForSelector("text=DEMO DATA", { timeout: 60000 }); await page.waitForTimeout(600);
out.specBadge = await page.getByText(t("Contract spec: VERIFIED", "مشخصات قرارداد: VERIFIED")).count();
await page.screenshot({ path: `${OUT}/p1c-${lang}-backtest-saved-spec.png` });
// 3) Rule Builder: new version of an existing strategy
await page.goto("http://127.0.0.1:4173/#/builder"); await page.waitForTimeout(1800);
const sel = page.getByLabel(t("Save to", "ذخیره در"));
const opt = await sel.locator("option", { hasText: "EMA Trend Cross" }).first().getAttribute("value");
await sel.selectOption(opt); await page.waitForTimeout(400);
await page.getByLabel(t("Period", "دوره")).first().fill("25");
await page.getByRole("button", { name: t("Save new version", "ذخیره نسخه جدید") }).click(); await page.waitForTimeout(1200);
out.versionToast = await page.getByText(t("Saved as version 2", "به‌عنوان نسخه 2 ذخیره شد")).count();
await page.screenshot({ path: `${OUT}/p1c-${lang}-builder-version.png` });
out.mainOverflow = await page.evaluate(() => { const m = document.querySelector("main"); return m ? m.scrollWidth - m.clientWidth : -1; });
out.errors = errs; console.log(JSON.stringify(out));
await b.close();
