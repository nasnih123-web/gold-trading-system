import { chromium } from "playwright";
const OUT = process.argv[2]; const only = process.argv[3];
const routes = [["dashboard","/"],["markets","/markets"],["chart","/chart"],["desk","/desk"],["trades","/trades"],["strategies","/strategies"],["builder","/builder"],["backtest","/backtest"],["ai","/ai"],["accounts","/accounts"],["funds","/funds"],["news","/news"],["analytics","/analytics"],["risk","/risk"],["notifications","/notifications"],["health","/health"],["settings","/settings"]];
const variants = [
  { tag: "fa-dark-1440", lang: "fa", theme: "dark", w: 1440, h: 900, all: true },
  { tag: "en-dark-1440", lang: "en", theme: "dark", w: 1440, h: 900, all: true },
  { tag: "fa-light-1440", lang: "fa", theme: "light", w: 1440, h: 900, pick: ["dashboard","chart","desk","markets"] },
  { tag: "en-light-1920", lang: "en", theme: "light", w: 1920, h: 1080, pick: ["dashboard","chart"] },
  { tag: "fa-dark-1366", lang: "fa", theme: "dark", w: 1366, h: 768, pick: ["dashboard","chart","desk"] },
  { tag: "en-dark-1024", lang: "en", theme: "dark", w: 1024, h: 768, pick: ["dashboard","chart","markets"] },
  { tag: "fa-dark-768", lang: "fa", theme: "dark", w: 768, h: 1024, pick: ["dashboard","markets"] },
  { tag: "fa-dark-390", lang: "fa", theme: "dark", w: 390, h: 844, pick: ["dashboard","markets","desk"], mobile: true },
];
const b = await chromium.launch();
const report = [];
for (const v of variants) {
  if (only && v.tag !== only) continue;
  const ctx = await b.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: 1, isMobile: !!v.mobile });
  await ctx.addInitScript((p) => localStorage.setItem("gts.prefs.v1", JSON.stringify(p)), { lang: v.lang, theme: v.theme, onboarded: true, glass: "auto", motion: "reduced" });
  const page = await ctx.newPage();
  const errs = []; page.on("pageerror", (e) => errs.push(String(e))); page.on("console", (m) => m.type() === "error" && errs.push(m.text()));
  for (const [name, path] of routes) {
    if (!v.all && !v.pick.includes(name)) continue;
    await page.goto(`http://127.0.0.1:4173/#${path}`); await page.waitForTimeout(1300);
    const ov = await page.evaluate(() => { const m = document.querySelector("main"); return { docOverflowX: document.documentElement.scrollWidth > window.innerWidth + 1, mainOverflowX: m ? m.scrollWidth > m.clientWidth + 1 : null }; });
    await page.screenshot({ path: `${OUT}/${v.tag}-${name}.png` });
    report.push({ shot: `${v.tag}-${name}`, ...ov });
  }
  if (v.tag === "fa-dark-1440") {
    await page.goto("http://127.0.0.1:4173/#/"); await page.waitForTimeout(800);
    await page.keyboard.press("Control+k"); await page.waitForTimeout(400); await page.screenshot({ path: `${OUT}/${v.tag}-command-palette.png` }); await page.keyboard.press("Escape");
    await page.getByRole("button", { name: /کنترل اضطراری/ }).click(); await page.waitForTimeout(400); await page.screenshot({ path: `${OUT}/${v.tag}-emergency.png` }); await page.keyboard.press("Escape");
    await page.evaluate(() => { const p = JSON.parse(localStorage.getItem("gts.prefs.v1")); p.onboarded = false; localStorage.setItem("gts.prefs.v1", JSON.stringify(p)); });
    await page.reload(); await page.waitForTimeout(900); await page.screenshot({ path: `${OUT}/${v.tag}-onboarding.png` });
    const glass = await page.evaluate(async () => ({ hasGpu: !!navigator.gpu, adapter: navigator.gpu ? !!(await navigator.gpu.requestAdapter()) : false }));
    report.push({ shot: "webgpu-probe", ...glass });
  }
  report.push({ variant: v.tag, errors: [...new Set(errs)].slice(0, 8) });
  await ctx.close();
}
await b.close();
console.log(JSON.stringify(report.filter((r) => r.errors?.length || r.docOverflowX || r.mainOverflowX || r.shot === "webgpu-probe"), null, 1));
