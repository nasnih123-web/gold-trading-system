import { useMemo, useState } from "react";
import { Lock } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Button, Card, DataTable, Delta, Field, Notice, PageHeader, Segmented, inputCls } from "@/design-system/ui";
import { accounts, instruments, positions, quote, trades } from "@/mocks/data";
import { useTick } from "@/hooks/useBackend";

export default function TradingDesk() {
  const { L, t, fmtNum, fmtDate } = useI18n();
  const { prefs, set } = usePrefs();
  const tick = useTick(3000);
  const [sym, setSym] = useState("XAUUSD");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [type, setType] = useState("MARKET");
  const [vol, setVol] = useState("0.01");
  const [entry, setEntry] = useState("");
  const [sl, setSl] = useState("");
  const [tp, setTp] = useState("");
  const ins = instruments.find((i) => i.symbol === sym)!;
  const q = quote(ins, tick);
  const px = type === "MARKET" ? (side === "BUY" ? q.ask : q.bid) : Number(entry) || 0;
  const calc = useMemo(() => {
    const v = Number(vol) || 0, s = Number(sl) || 0, tpv = Number(tp) || 0;
    // Illustrative only: assumes contract size 100 for XAUUSD (real value comes from broker in Phase 1).
    const cs = ins.symbol === "XAUUSD" ? 100 : 1;
    const risk = s ? Math.abs(px - s) * v * cs : null;
    const reward = tpv ? Math.abs(tpv - px) * v * cs : null;
    return { risk, reward, rr: risk && reward ? reward / risk : null, margin: px * v * cs / 100, spread: q.spread * v * cs };
  }, [vol, sl, tp, px, ins.symbol, q.spread]);
  const reasons = [L("Phase 0: order execution is not implemented.", "فاز صفر: اجرای سفارش پیاده‌سازی نشده است."), L("No broker connector configured.", "هیچ اتصال بروکری پیکربندی نشده است."), L("Risk policy not confirmed.", "سیاست ریسک تأیید نشده است.")];
  return (
    <div>
      <PageHeader title={t("tradingDesk")} subtitle={L("Order ticket with live risk preview. Submission is locked in Phase 0.", "برگه سفارش با پیش‌نمایش ریسک. ارسال در فاز صفر قفل است.")} />
      <div className="grid gap-3 xl:grid-cols-[420px_1fr]">
        <Card title={L("Order ticket", "برگه سفارش")} demo>
          <div className="grid gap-3">
            <Field label={L("Account", "حساب")}>{(id) => <select id={id} className={inputCls} value={prefs.accountId} onChange={(e) => set("accountId", e.target.value)}>{accounts.map((a) => <option key={a.id} value={a.id}>{a.alias}</option>)}</select>}</Field>
            <Field label={L("Instrument", "دارایی")}>{(id) => <select id={id} className={inputCls} value={sym} onChange={(e) => setSym(e.target.value)}>{instruments.map((i) => <option key={i.symbol}>{i.symbol}</option>)}</select>}</Field>
            <div className="grid grid-cols-2 gap-2">
              <button type="button" aria-pressed={side === "SELL"} onClick={() => setSide("SELL")} className={`rounded-[12px] border p-3 text-start transition-all ${side === "SELL" ? "border-neg bg-[var(--neg-soft)]" : "border-line"}`}><div className="text-[12px] text-neg">SELL</div><div className="num text-[17px] font-semibold">{fmtNum(q.bid, ins.digits)}</div></button>
              <button type="button" aria-pressed={side === "BUY"} onClick={() => setSide("BUY")} className={`rounded-[12px] border p-3 text-start transition-all ${side === "BUY" ? "border-pos bg-[var(--pos-soft)]" : "border-line"}`}><div className="text-[12px] text-pos">BUY</div><div className="num text-[17px] font-semibold">{fmtNum(q.ask, ins.digits)}</div></button>
            </div>
            <Segmented label={L("Order type", "نوع سفارش")} value={type} onChange={setType} options={[{ value: "MARKET", label: "Market" }, { value: "LIMIT", label: "Limit" }, { value: "STOP", label: "Stop" }]} />
            <div className="grid grid-cols-2 gap-3">
              <Field label={L("Volume (lots)", "حجم (لات)")}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" value={vol} onChange={(e) => setVol(e.target.value)} />}</Field>
              <Field label={L("Entry price", "قیمت ورود")}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" disabled={type === "MARKET"} placeholder={type === "MARKET" ? "Market" : "0.00"} value={entry} onChange={(e) => setEntry(e.target.value)} />}</Field>
              <Field label="Stop Loss">{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" value={sl} onChange={(e) => setSl(e.target.value)} placeholder="0.00" />}</Field>
              <Field label="Take Profit">{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" value={tp} onChange={(e) => setTp(e.target.value)} placeholder="0.00" />}</Field>
            </div>
            <dl className="grid grid-cols-2 gap-y-1.5 rounded-[12px] bg-surface-2 p-3 text-[12.5px]">
              <dt className="text-fg-3">{L("Risk amount", "مبلغ ریسک")}</dt><dd className="num text-end">{calc.risk != null ? `$${fmtNum(calc.risk)}` : "—"}</dd>
              <dt className="text-fg-3">{L("Est. margin", "مارجین تخمینی")}</dt><dd className="num text-end">${fmtNum(calc.margin)}</dd>
              <dt className="text-fg-3">{L("Est. spread cost", "هزینه اسپرد")}</dt><dd className="num text-end">${fmtNum(calc.spread)}</dd>
              <dt className="text-fg-3">{L("Commission", "کمیسیون")}</dt><dd className="text-end text-fg-3">{L("broker-defined", "طبق بروکر")}</dd>
              <dt className="text-fg-3">{L("Risk / Reward", "ریسک به ریوارد")}</dt><dd className="num text-end">{calc.rr ? `1 : ${fmtNum(calc.rr)}` : "—"}</dd>
            </dl>
            <p className="text-[11px] text-fg-3">{L("Estimates assume a 100 oz contract and 1:100 leverage for illustration; real specs come from the broker.", "تخمین‌ها برای نمایش، قرارداد ۱۰۰ اونسی و اهرم ۱:۱۰۰ را فرض می‌کنند؛ مشخصات واقعی از بروکر دریافت می‌شود.")}</p>
            <Button size="lg" variant={side === "BUY" ? "buy" : "sell"} icon={<Lock size={16} />} disabledReason={reasons.join(" ")}>{side} {vol} {sym}</Button>
            <Notice tone="warn" icon={<Lock size={15} className="mt-[2px] shrink-0" />}><div className="font-semibold text-warn">{t("tradingLocked")}</div><ul className="mt-1 list-disc ps-4">{reasons.map((r) => <li key={r}>{r}</li>)}</ul></Notice>
          </div>
        </Card>
        <div className="grid content-start gap-3">
          <Card title={L("Open orders & positions", "سفارش‌ها و موقعیت‌های باز")} demo bodyClass="p-0">
            <DataTable caption="Open" rowKey={(r) => r.id} rows={positions} columns={[
              { key: "s", header: L("Symbol", "نماد"), render: (r) => <b>{r.symbol}</b> }, { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
              { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => fmtNum(r.vol) }, { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => fmtNum(r.entry) },
              { key: "sl", header: "SL", num: true, render: (r) => fmtNum(r.sl) }, { key: "tp", header: "TP", num: true, render: (r) => fmtNum(r.tp) },
              { key: "p", header: "P&L", num: true, render: (r) => <Delta v={r.pnl} /> }]} />
          </Card>
          <Card title={L("Order history", "تاریخچه سفارش‌ها")} demo bodyClass="p-0">
            <DataTable caption="Order history" pageSize={6} rowKey={(r) => r.id} rows={trades} columns={[
              { key: "c", header: L("Time", "زمان"), sort: (r) => r.closed, render: (r) => <span className="num">{fmtDate(r.closed)}</span> },
              { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
              { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => fmtNum(r.entry) }, { key: "x", header: L("Exit", "خروج"), num: true, render: (r) => fmtNum(r.exit) },
              { key: "p", header: "P&L", num: true, sort: (r) => r.pnl, render: (r) => <Delta v={r.pnl} /> }]} />
          </Card>
        </div>
      </div>
    </div>
  );
}
