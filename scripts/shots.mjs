// UI smoke test + screenshots.
//   Web build:      node scripts/shots.mjs --url http://127.0.0.1:4173 --out shots
//   Real desktop:   node scripts/shots.mjs --cdp http://127.0.0.1:9222 --out shots
// In --cdp mode the script attaches to the running Tauri app's WebView2 (started with
// WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9222), so the screenshots and the
// "Backend: up" assertion come from the installed Windows application talking to its bundled sidecar.
import { chromium } from "playwright";
import fs from "node:fs";

const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const OUT = arg("--out", "shots");
const URL_ = arg("--url");
const CDP = arg("--cdp");
const REQUIRE_BACKEND = process.argv.includes("--require-backend");
fs.mkdirSync(OUT, { recursive: true });

const routes = [
  ["dashboard", "/"], ["markets", "/markets"], ["chart", "/chart"], ["desk", "/desk"], ["trades", "/trades"], ["analytics", "/analytics"], ["news", "/news"],
  ["strategies", "/strategies"], ["builder", "/builder"], ["backtest", "/backtest"], ["data", "/data"],
  ["ai", "/ai"], ["accounts", "/accounts"], ["risk", "/risk"], ["health", "/health"], ["settings", "/settings"],
];
const variants = [
  { tag: "en-dark", lang: "en", theme: "dark", all: true },
  { tag: "en-light", lang: "en", theme: "light", all: true },
  { tag: "fa-dark", lang: "fa", theme: "dark", pick: ["dashboard", "chart", "desk", "backtest", "settings"] },
  { tag: "fa-light", lang: "fa", theme: "light", pick: ["dashboard", "markets", "risk"] },
];

let browser, page, base;
if (CDP) {
  for (let i = 0; i < 40 && !browser; i++) {
    try { browser = await chromium.connectOverCDP(CDP, { timeout: 10000 }); }
    catch (e) { if (i === 39) throw e; await new Promise((r) => setTimeout(r, 3000)); }
  }
  const ctx = browser.contexts()[0];
  page = ctx.pages()[0] ?? (await ctx.waitForEvent("page"));
  // The WebView can still be on about:blank when DevTools first answers; wait for the app origin before using it
  // (goto about:blank#/ then localStorage throws "Access is denied for this document").
  for (let i = 0; i < 60 && !/^https?:/.test(page.url()); i++) await new Promise((r) => setTimeout(r, 1000));
  if (!/^https?:/.test(page.url())) throw new Error(`app page never loaded (url: ${page.url()})`);
  await page.waitForLoadState("domcontentloaded").catch(() => {});
  base = page.url().split("#")[0];
  await page.setViewportSize?.({ width: 1440, height: 900 }).catch(() => {});
} else {
  browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  page = await ctx.newPage();
  base = URL_;
}
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

const report = { mode: CDP ? "tauri-webview2" : "web", base, backend: "unknown", shots: [], overflow: [], errors };
const setPrefs = async (v) => {
  for (let i = 0; ; i++) {
    try {
      await page.goto(`${base}#/`);
      await page.evaluate((p) => localStorage.setItem("gts.prefs.v1", JSON.stringify(p)),
        { lang: v.lang, theme: v.theme, onboarded: true, glass: "auto", motion: "reduced" });
      break;
    } catch (e) { if (i >= 4) throw e; await page.waitForTimeout(2000); }
  }
  await page.reload();
};

// Backend reachability as the UI sees it (status bar text).
await setPrefs(variants[0]);
try {
  await page.getByText("Backend: up").first().waitFor({ timeout: CDP ? 90000 : 30000 });
  report.backend = "up";
} catch { report.backend = "not up"; }
report.webgpu = await page.evaluate(async () => ({ hasGpu: !!navigator.gpu, adapter: navigator.gpu ? !!(await navigator.gpu.requestAdapter().catch(() => null)) : false }));
report.userAgent = await page.evaluate(() => navigator.userAgent);

for (const v of variants) {
  await setPrefs(v);
  for (const [name, path] of routes) {
    if (!v.all && !v.pick.includes(name)) continue;
    await page.goto(`${base}#${path}`);
    await page.waitForTimeout(1200);
    const ov = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    if (ov) report.overflow.push(`${v.tag}-${name}`);
    const file = `${OUT}/${v.tag}-${name}.png`;
    await page.screenshot({ path: file });
    report.shots.push(file);
  }
}
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(report, null, 2));
console.log(JSON.stringify({ ...report, shots: report.shots.length, errors: [...new Set(errors)].slice(0, 10) }, null, 2));
if (!CDP) await browser.close();
const done = (c) => setTimeout(() => process.exit(c), 100);
if (REQUIRE_BACKEND && report.backend !== "up") { console.error("Backend never reported up"); done(2); } else done(0);
