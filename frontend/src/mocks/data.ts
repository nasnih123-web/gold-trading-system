/**
 * DEMO DATA ONLY. Synthetic, deterministic values for UI design. Never real quotes, balances or results.
 * Every consumer must render a DEMO badge next to anything derived from this file.
 */
export const IS_DEMO = true as const;

function rng(seed: number) { return () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export interface Instrument { symbol: string; en: string; fa: string; group: "global" | "iran" | "coins"; ccy: string; price: number; digits: number; spreadPct: number; provider: string }
export const instruments: Instrument[] = [
  { symbol: "XAUUSD", en: "Gold / US Dollar", fa: "انس طلا / دلار", group: "global", ccy: "USD", price: 2650.4, digits: 2, spreadPct: 0.0001, provider: "demo-synthetic" },
  { symbol: "XAGUSD", en: "Silver / US Dollar", fa: "نقره / دلار", group: "global", ccy: "USD", price: 31.2, digits: 3, spreadPct: 0.0006, provider: "demo-synthetic" },
  { symbol: "DXY", en: "US Dollar Index", fa: "شاخص دلار", group: "global", ccy: "IDX", price: 104.6, digits: 2, spreadPct: 0.0002, provider: "demo-synthetic" },
  { symbol: "IR-GOLD18", en: "18K Gold (gram)", fa: "طلای ۱۸ عیار (گرم)", group: "iran", ccy: "IRR", price: 61_000_000, digits: 0, spreadPct: 0.002, provider: "demo-synthetic" },
  { symbol: "IR-MELTED", en: "Melted Gold (mesghal)", fa: "طلای آب‌شده (مثقال)", group: "iran", ccy: "IRR", price: 264_000_000, digits: 0, spreadPct: 0.003, provider: "demo-synthetic" },
  { symbol: "IR-USD", en: "USD Free Market", fa: "دلار آزاد", group: "iran", ccy: "IRR", price: 1_050_000, digits: 0, spreadPct: 0.002, provider: "demo-synthetic" },
  { symbol: "IR-EMAMI", en: "Emami Coin", fa: "سکه امامی", group: "coins", ccy: "IRR", price: 690_000_000, digits: 0, spreadPct: 0.004, provider: "demo-synthetic" },
  { symbol: "IR-BAHAR", en: "Bahar Azadi Coin", fa: "سکه بهار آزادی", group: "coins", ccy: "IRR", price: 640_000_000, digits: 0, spreadPct: 0.004, provider: "demo-synthetic" },
  { symbol: "IR-HALF", en: "Half Coin", fa: "نیم‌سکه", group: "coins", ccy: "IRR", price: 370_000_000, digits: 0, spreadPct: 0.006, provider: "demo-synthetic" },
  { symbol: "IR-QUARTER", en: "Quarter Coin", fa: "ربع‌سکه", group: "coins", ccy: "IRR", price: 225_000_000, digits: 0, spreadPct: 0.007, provider: "demo-synthetic" },
];

export function quote(i: Instrument, tick = 0) {
  const r = rng(i.symbol.length * 977 + tick * 13 + 7);
  const chg = (r() - 0.48) * 1.6;
  const last = i.price * (1 + chg / 100);
  const spread = last * i.spreadPct;
  return { last, bid: last - spread / 2, ask: last + spread / 2, spread, chg: last - i.price, chgPct: chg, quality: "DEMO" as const, ts: new Date() };
}

export interface Candle { t: number; o: number; h: number; l: number; c: number; v: number }
export function candles(symbol: string, n = 220, tfMin = 60): Candle[] {
  const ins = instruments.find((x) => x.symbol === symbol) ?? instruments[0];
  const r = rng(symbol.length * 31 + tfMin);
  let p = ins.price * 0.96; const out: Candle[] = [];
  let t = Date.UTC(2026, 10, 1);
  for (let k = 0; k < n; k++) {
    const o = p; const c = o * (1 + (r() - 0.485) * 0.008);
    const h = Math.max(o, c) * (1 + r() * 0.003); const l = Math.min(o, c) * (1 - r() * 0.003);
    out.push({ t, o, h, l, c, v: Math.round(200 + r() * 4000) }); p = c; t += tfMin * 60_000;
  }
  return out;
}

export function equityCurve(days = 120, start = 95) {
  const r = rng(42); let v = start; const out: [number, number][] = [];
  let t = Date.UTC(2026, 7, 20);
  for (let k = 0; k < days; k++) { v *= 1 + (r() - 0.46) * 0.018; out.push([t, +v.toFixed(2)]); t += 86_400_000; }
  return out;
}

export const accounts = [
  { id: "acc-demo-1", alias: "MT5 Demo — Gold", type: "MT5_DEMO", broker: "Demo Broker Ltd", number: "••••4821", ccy: "USD", balance: 97.42, equity: 98.15, margin: 6.2, free: 91.95, pnl: 0.73, status: "demo", sync: "2026-12-21T03:40:00Z" },
  { id: "acc-demo-2", alias: "Manual — Iran Coins", type: "MANUAL", broker: "—", number: "••••0007", ccy: "IRR", balance: 1_380_000_000, equity: 1_392_000_000, margin: 0, free: 1_392_000_000, pnl: 12_000_000, status: "manual", sync: "2026-12-20T18:00:00Z" },
  { id: "acc-demo-3", alias: "MT5 Live (not connected)", type: "MT5_LIVE", broker: "—", number: "—", ccy: "USD", balance: 0, equity: 0, margin: 0, free: 0, pnl: 0, status: "disconnected", sync: null },
];

export const positions = [
  { id: "p1", symbol: "XAUUSD", dir: "BUY", vol: 0.01, entry: 2641.2, cur: 2650.4, sl: 2628.0, tp: 2672.0, pnl: 0.92, comm: 0.07, open: "2026-12-20T09:14:00Z", strategy: "London Breakout v3", account: "acc-demo-1" },
  { id: "p2", symbol: "XAUUSD", dir: "SELL", vol: 0.01, entry: 2652.1, cur: 2650.4, sl: 2661.0, tp: 2635.0, pnl: 0.17, comm: 0.07, open: "2026-12-21T01:02:00Z", strategy: "FVG Reversion v1", account: "acc-demo-1" },
  { id: "p3", symbol: "XAGUSD", dir: "BUY", vol: 0.01, entry: 31.36, cur: 31.2, sl: 30.9, tp: 32.1, pnl: -0.36, comm: 0.05, open: "2026-12-19T14:40:00Z", strategy: "Manual", account: "acc-demo-1" },
];

export const trades = Array.from({ length: 23 }, (_, k) => {
  const r = rng(100 + k); const win = r() > 0.42; const pnl = +(win ? r() * 2.4 + 0.2 : -(r() * 1.6 + 0.2)).toFixed(2);
  return { id: `t${k + 1}`, symbol: k % 5 === 0 ? "XAGUSD" : "XAUUSD", dir: r() > 0.5 ? "BUY" : "SELL", vol: 0.01, entry: +(2600 + r() * 60).toFixed(2),
    exit: +(2600 + r() * 60).toFixed(2), pnl, closed: new Date(Date.UTC(2026, 11, 20) - k * 26 * 3600_000).toISOString(), strategy: ["London Breakout v3", "FVG Reversion v1", "Manual"][k % 3] };
});

export const strategies = [
  { id: "s1", name: "London Breakout", version: 3, instrument: "XAUUSD", tf: "M15", type: "Breakout", status: "paper", win: null, pf: null, dd: null, trades: 0, backtest: "not_run", validation: "valid", updated: "2026-12-18T10:00:00Z" },
  { id: "s2", name: "FVG Reversion", version: 1, instrument: "XAUUSD", tf: "M5", type: "SMC / ICT", status: "draft", win: null, pf: null, dd: null, trades: 0, backtest: "not_run", validation: "unvalidated", updated: "2026-12-19T08:30:00Z" },
  { id: "s3", name: "Coin Premium Spread", version: 2, instrument: "IR-EMAMI", tf: "D1", type: "Spread / Fundamental", status: "draft", win: null, pf: null, dd: null, trades: 0, backtest: "not_run", validation: "unvalidated", updated: "2026-12-15T12:00:00Z" },
  { id: "s4", name: "Wyckoff Spring (imported Pine)", version: 1, instrument: "XAUUSD", tf: "H1", type: "Pine Script", status: "archived", win: null, pf: null, dd: null, trades: 0, backtest: "not_run", validation: "invalid", updated: "2026-12-10T12:00:00Z" },
];

export const signals = [
  { id: "g1", strategy: "London Breakout v3", symbol: "XAUUSD", dir: "BUY", entry: 2648.5, sl: 2639.0, tp: 2667.5, conf: 0.62, at: "2026-12-21T03:15:00Z" },
  { id: "g2", strategy: "FVG Reversion v1", symbol: "XAUUSD", dir: "SELL", entry: 2652.0, sl: 2659.0, tp: 2638.0, conf: 0.55, at: "2026-12-21T01:00:00Z" },
  { id: "g3", strategy: "Coin Premium Spread v2", symbol: "IR-EMAMI", dir: "BUY", entry: 688_000_000, sl: 676_000_000, tp: 712_000_000, conf: 0.48, at: "2026-12-20T09:00:00Z" },
];

export const calendar = [
  { id: "e1", event: "US CPI (YoY)", country: "US", ccy: "USD", at: "2027-01-13T13:30:00Z", forecast: "2.7%", previous: "2.7%", actual: null, impact: "high", source: "demo" },
  { id: "e2", event: "Non-Farm Payrolls", country: "US", ccy: "USD", at: "2027-01-08T13:30:00Z", forecast: "155K", previous: "227K", actual: null, impact: "high", source: "demo" },
  { id: "e3", event: "FOMC Rate Decision", country: "US", ccy: "USD", at: "2027-01-27T19:00:00Z", forecast: "4.50%", previous: "4.50%", actual: null, impact: "high", source: "demo" },
  { id: "e4", event: "US 10Y Treasury Auction", country: "US", ccy: "USD", at: "2027-01-12T18:00:00Z", forecast: "—", previous: "4.24%", actual: null, impact: "medium", source: "demo" },
  { id: "e5", event: "Initial Jobless Claims", country: "US", ccy: "USD", at: "2026-12-24T13:30:00Z", forecast: "225K", previous: "220K", actual: null, impact: "medium", source: "demo" },
  { id: "e6", event: "ECB Rate Decision", country: "EU", ccy: "EUR", at: "2027-01-30T13:15:00Z", forecast: "3.00%", previous: "3.00%", actual: null, impact: "high", source: "demo" },
];

export const news = [
  { id: "n1", title: { en: "Sample headline: Gold steadies as traders await US data", fa: "تیتر نمونه: طلا در انتظار داده‌های آمریکا ثابت ماند" }, source: "DEMO feed", at: "2026-12-21T02:10:00Z", market: "global", sentiment: "neutral" },
  { id: "n2", title: { en: "Sample headline: Dollar index edges higher", fa: "تیتر نمونه: شاخص دلار اندکی بالا رفت" }, source: "DEMO feed", at: "2026-12-20T21:40:00Z", market: "global", sentiment: "bearish" },
  { id: "n3", title: { en: "Sample headline: Coin premium narrows in Tehran market", fa: "تیتر نمونه: حباب سکه در بازار تهران کاهش یافت" }, source: "DEMO feed", at: "2026-12-20T11:00:00Z", market: "iran", sentiment: "neutral" },
  { id: "n4", title: { en: "Sample headline: Central bank gold demand remains firm", fa: "تیتر نمونه: تقاضای بانک‌های مرکزی برای طلا پایدار است" }, source: "DEMO feed", at: "2026-12-19T15:00:00Z", market: "global", sentiment: "bullish" },
];

export const funds = [
  { id: "f1", type: "deposit", amount: 100, ccy: "USD", at: "2026-08-20T10:00:00Z", method: "Bank transfer", provider: "Demo Broker Ltd", status: "manual", ref: "DEP-0001", source: "Manual entry", verify: "unverified" },
  { id: "f2", type: "withdrawal", amount: 5, ccy: "USD", at: "2026-11-02T10:00:00Z", method: "Bank transfer", provider: "Demo Broker Ltd", status: "manual", ref: "WDR-0001", source: "Manual entry", verify: "unverified" },
  { id: "f3", type: "adjustment", amount: -0.35, ccy: "USD", at: "2026-11-30T00:00:00Z", method: "Swap", provider: "Demo Broker Ltd", status: "synced", ref: "ADJ-0003", source: "Demo sync", verify: "confirmed" },
  { id: "f4", type: "deposit", amount: 1_380_000_000, ccy: "IRR", at: "2026-09-01T08:00:00Z", method: "Cash purchase", provider: "Manual", status: "manual", ref: "IR-0001", source: "Manual entry", verify: "unverified" },
];

export const notifications = [
  { id: "x1", kind: "signal", title: { en: "New signal: XAUUSD BUY", fa: "سیگنال جدید: خرید XAUUSD" }, at: "2026-12-21T03:15:00Z", read: false, sev: "info" },
  { id: "x2", kind: "risk", title: { en: "Risk policy not configured — trading locked", fa: "سیاست ریسک تعیین نشده — معاملات قفل است" }, at: "2026-12-21T00:00:00Z", read: false, sev: "warn" },
  { id: "x3", kind: "feed", title: { en: "Data feed: running on DEMO synthetic source", fa: "منبع داده: در حال اجرا با منبع نمایشی" }, at: "2026-12-20T22:00:00Z", read: true, sev: "info" },
  { id: "x4", kind: "broker", title: { en: "MT5 connector not configured", fa: "اتصال MT5 پیکربندی نشده" }, at: "2026-12-20T20:00:00Z", read: true, sev: "warn" },
  { id: "x5", kind: "tp", title: { en: "Take profit hit (demo): XAUUSD +1.84", fa: "حد سود فعال شد (نمایشی): XAUUSD +1.84" }, at: "2026-12-19T16:20:00Z", read: true, sev: "success" },
  { id: "x6", kind: "api", title: { en: "AI provider: no API key (expected in Phase 0)", fa: "ارائه‌دهنده AI: بدون کلید (در فاز صفر طبیعی است)" }, at: "2026-12-19T10:00:00Z", read: true, sev: "info" },
];

export const audit = [
  { at: "2026-12-21T03:41:00Z", cat: "SECURITY", action: "local_token_issued", actor: "desktop-shell" },
  { at: "2026-12-21T03:41:01Z", cat: "SYSTEM", action: "backend_started", actor: "desktop-shell" },
  { at: "2026-12-21T03:41:02Z", cat: "TRADING", action: "trading_lock_asserted", actor: "risk-engine" },
  { at: "2026-12-20T19:12:00Z", cat: "CONFIG", action: "theme_changed", actor: "user" },
];
