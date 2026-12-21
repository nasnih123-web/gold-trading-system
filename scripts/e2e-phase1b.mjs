import { chromium } from "playwright";
const OUT = process.argv[2]; const lang = process.argv[3] ?? "en"; const en = lang === "en";
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
await ctx.addInitScript((p) => localStorage.setItem("gts.prefs.v1", JSON.stringify(p)), { lang, theme: "dark", onboarded: true, glass: "auto", motion: "reduced" });
const page = await ctx.newPage(); const errs = []; const out = {};
page.on("pageerror", (e) => errs.push(String(e))); page.on("console", (m) => m.type() === "error" && errs.push(m.text()));
// 1) Rule Builder: validate + save
await page.goto("http://127.0.0.1:4173/#/builder"); await page.waitForTimeout(2000);
const nm = (en ? "E2E Builder EMA " : "استراتژی آزمایشی ") + Date.now() % 10000;
await page.getByLabel(en ? "Strategy name" : "نام استراتژی").fill(nm);
await page.getByRole("button", { name: en ? "Validate" : "اعتبارسنجی" }).click(); await page.waitForTimeout(800);
out.validated = await page.getByText(en ? /Valid — the backend accepts/ : /معتبر — Backend/).count();
await page.getByRole("button", { name: en ? "Save draft" : "ذخیره پیش‌نویس" }).click(); await page.waitForTimeout(1000);
await page.screenshot({ path: `${OUT}/p1b-${lang}-rule-builder.png` });
// 2) Backtest with % risk sizing on $100
await page.goto("http://127.0.0.1:4173/#/backtest"); await page.waitForTimeout(2000);
await page.getByLabel(en ? "Contract size (units/lot)" : "اندازه قرارداد (واحد/لات)").fill("100");
await page.getByRole("radio", { name: en ? "% risk per trade" : "٪ ریسک هر معامله" }).click();
await page.getByRole("button", { name: en ? /Run backtest/ : /اجرای بک‌تست/ }).click();
await page.waitForSelector("text=DEMO DATA", { timeout: 60000 }); await page.waitForTimeout(600);
out.skippedWarning = await page.getByText(/signals skipped/).count();
await page.screenshot({ path: `${OUT}/p1b-${lang}-risk-sizing-100usd.png` });
// 3) Walk-forward on $5000
await page.getByLabel(en ? "Starting capital ($)" : "سرمایه اولیه ($)").fill("5000");
await page.getByRole("tab", { name: "Walk Forward" }).click(); await page.waitForTimeout(400);
await page.getByLabel(/indicators\.fast\.period/).fill("10, 20, 30");
await page.getByLabel(/indicators\.slow\.period/).fill("50, 100, 150");
const t0 = Date.now();
await page.getByRole("button", { name: en ? "Run walk-forward" : "اجرای Walk-forward" }).click();
await page.waitForSelector(en ? "text=Efficiency (OOS ÷ IS)" : "text=کارایی (خارج ÷ داخل)", { timeout: 120000 }); out.wf_ms = Date.now() - t0;
await page.waitForTimeout(600); await page.locator("table").last().scrollIntoViewIfNeeded(); await page.waitForTimeout(300); await page.screenshot({ path: `${OUT}/p1b-${lang}-walk-forward.png` });
out.wfOverflow = await page.evaluate(() => { const m = document.querySelector("main"); return m ? m.scrollWidth - m.clientWidth : -1; });
// 4) Strategies list includes the saved one
await page.goto("http://127.0.0.1:4173/#/strategies"); await page.waitForTimeout(1500);
out.savedListed = await page.getByText(nm).count();
out.overflowX = await page.evaluate(() => [...document.querySelectorAll("main *")].filter((e) => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX === "visible").length); out.errors = errs; console.log(JSON.stringify(out));
await b.close();
