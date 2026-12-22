import { useMemo, useState } from "react";
import { Lock, Send } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Button, Card, DataTable, Delta, DemoBadge, Field, Notice, PageHeader, Segmented, StateView, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { apiPost, newIdempotencyKey, type ContractSpecRow, type ExecStatus, type OrderRow, type PlaceOrderResult, type PositionRow, type QuoteRow } from "@/services/api";
import { OfflineNotice, useAccounts } from "./common";

const SYMBOLS = ["XAUUSD", "IR-GOLD18", "IR-MELTED", "IR-EMAMI", "IR-BAHAR", "IR-HALF", "IR-QUARTER", "IR-USD-FREE"];

export default function TradingDesk() {
  const { L, t, fmtNum, fmtDate } = useI18n();
  const { set } = usePrefs();
  const accs = useAccounts();
  const [sym, setSym] = useState("XAUUSD");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [type, setType] = useState("MARKET");
  const [vol, setVol] = useState("0.01");
  const [entry, setEntry] = useState("");
  const [sl, setSl] = useState("");
  const [tp, setTp] = useState("");
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(newIdempotencyKey());
  const [last, setLast] = useState<PlaceOrderResult | null>(null);
  const quotes = useApi<QuoteRow[]>(accs.online ? "/market/quotes" : null, 5000);
  const spec = useApi<ContractSpecRow>(accs.online ? `/instruments/${sym}/spec` : null);
  const status = useApi<ExecStatus>(accs.online ? "/execution/status" : null, 15000);
  const positions = useApi<PositionRow[]>(accs.online ? "/execution/positions?status=OPEN" : null, 5000);
  const orders = useApi<OrderRow[]>(accs.online ? "/execution/orders" : null, 8000);
  const acc = accs.selected;
  const q = quotes.data?.find((x) => x.symbol === sym);
  const px = type === "MARKET" ? (q ? Number((side === "BUY" ? q.ask : q.bid) ?? 0) : 0) : Number(entry) || 0;
  const s = spec.data;
  const vpu = s?.tick_size && s?.tick_value && !s.conversion_missing ? Number(s.tick_value) / Number(s.tick_size) * (s.cross_currency && s.fx_rate ? Number(s.fx_rate) : 1) : null;
  const calc = useMemo(() => {
    const v = Number(vol) || 0, slv = Number(sl) || 0, tpv = Number(tp) || 0;
    if (!vpu || !px) return null;
    const risk = slv ? Math.abs(px - slv) * v * vpu : null;
    const reward = tpv ? Math.abs(tpv - px) * v * vpu : null;
    const cs = Number(s?.contract_size) || 0, lev = Number(s?.leverage) || 0, mr = Number(s?.margin_rate) || 0;
    const margin = cs ? (mr ? px * v * cs * mr : lev ? (px * v * cs) / lev : null) : null;
    const spread = q && q.ask != null && q.bid != null ? (Number(q.ask) - Number(q.bid)) * v * vpu : null;
    const comm = s?.commission_per_lot_side ? Number(s.commission_per_lot_side) * v * 2 : null;
    return { risk, reward, rr: risk && reward ? reward / risk : null, margin, spread, comm };
  }, [vol, sl, tp, px, vpu, q, s]);
  const isPaper = acc?.account_type === "PAPER";
  const liveReasons = status.data?.live.reasons ?? [];
  const blocker = !accs.online ? L("Backend offline.", "Backend آفلاین است.")
    : !acc ? L("Create or select an account (a PAPER account for simulated trading).", "یک حساب بسازید یا انتخاب کنید (حساب کاغذی برای معامله شبیه‌سازی‌شده).")
    : !isPaper ? L("Live order refused: ", "سفارش واقعی رد شد: ") + liveReasons.join(" ")
    : !s?.exists || s.missing_for_sizing.length ? L(`Save a complete contract spec for ${sym} (Risk page) - P&L is never guessed.`, `مشخصات کامل قرارداد ${sym} را ذخیره کنید (صفحه ریسک) - سود و زیان هرگز حدس زده نمی‌شود.`)
    : status.data?.emergency.stop_new_trades ? L("Emergency stop is active.", "توقف اضطراری فعال است.")
    : !(Number(vol) > 0) ? L("Enter a volume.", "حجم را وارد کنید.") : type !== "MARKET" && !(Number(entry) > 0) ? L("Enter a price.", "قیمت را وارد کنید.") : busy ? "…" : undefined;
  const submit = async () => {
    if (!acc) return;
    setBusy(true);
    try {
      const r = await apiPost<PlaceOrderResult>("/execution/orders", { account_id: acc.id, symbol: sym, side, order_type: type, volume: vol, price: type === "MARKET" ? null : entry,
        stop_loss: sl || null, take_profit: tp || null, idempotency_key: key });
      setLast(r); setKey(newIdempotencyKey()); positions.reload(); orders.reload(); accs.reload();
      toast({ kind: r.order.status === "REJECTED" ? "warn" : "success", title: `${L("Paper order", "سفارش کاغذی")} ${r.order.status}`, body: r.order.reason ?? `${r.order.side} ${r.order.volume} ${r.order.symbol} @ ${r.order.executed_price ?? r.order.requested_price} (${r.price_source})` });
    } catch (e) { toast({ kind: "warn", title: L("Order not accepted", "سفارش پذیرفته نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const fmtQ = (v?: string | null) => (v ? fmtNum(Number(v), sym === "XAUUSD" ? 2 : 0) : "—");
  return (
    <div>
      <PageHeader demo={false} title={t("tradingDesk")} subtitle={L("Paper trading with live risk preview and the risk-policy gate. Live trading is OFF; this build has no live order adapter.", "معامله کاغذی با پیش‌نمایش ریسک و دروازه سیاست ریسک. معاملات واقعی خاموش است؛ این نسخه رابط سفارش واقعی ندارد.")} />
      <OfflineNotice />
      <div className="grid gap-3 xl:grid-cols-[440px_1fr]">
        <Card title={L("Order ticket", "برگه سفارش")} actions={acc ? <Badge tone={isPaper ? "teal" : "neg"}>{isPaper ? "PAPER" : "LIVE 🔒"}</Badge> : undefined}>
          <div className="grid gap-3">
            <Field label={L("Account", "حساب")}>{(id) => <select id={id} className={inputCls} value={acc?.id ?? ""} onChange={(e) => set("accountId", e.target.value)}>{accs.list.length ? accs.list.map((a) => <option key={a.id} value={a.id}>{a.alias} · {a.account_type}</option>) : <option value="">{L("No account", "بدون حساب")}</option>}</select>}</Field>
            <Field label={L("Instrument", "دارایی")}>{(id) => <select id={id} className={inputCls} value={sym} onChange={(e) => setSym(e.target.value)}>{SYMBOLS.map((x) => <option key={x}>{x}</option>)}</select>}</Field>
            <div className="grid grid-cols-2 gap-2">
              <button type="button" aria-pressed={side === "SELL"} onClick={() => setSide("SELL")} className={`rounded-[12px] border p-3 text-start transition-all ${side === "SELL" ? "border-neg bg-[var(--neg-soft)]" : "border-line"}`}><div className="text-[12px] text-neg">SELL · Bid</div><div className="num text-[17px] font-semibold">{fmtQ(q?.bid)}</div></button>
              <button type="button" aria-pressed={side === "BUY"} onClick={() => setSide("BUY")} className={`rounded-[12px] border p-3 text-start transition-all ${side === "BUY" ? "border-pos bg-[var(--pos-soft)]" : "border-line"}`}><div className="text-[12px] text-pos">BUY · Ask</div><div className="num text-[17px] font-semibold">{fmtQ(q?.ask)}</div></button>
            </div>
            {q && <div className="text-[11.5px] text-fg-3">{L("Quote source", "منبع قیمت")}: <Badge tone={q.data_quality === "DEMO" ? "warn" : "teal"}>{q.data_quality}</Badge> {q.source ?? q.provider_id}</div>}
            <Segmented label={L("Order type", "نوع سفارش")} value={type} onChange={setType} options={[{ value: "MARKET", label: "Market" }, { value: "LIMIT", label: "Limit" }, { value: "STOP", label: "Stop" }]} />
            <div className="grid grid-cols-2 gap-3">
              <Field label={`${L("Volume", "حجم")} (${s?.unit ?? "LOT"})`}>{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" value={vol} onChange={(e) => setVol(e.target.value)} />}</Field>
              <Field label={L("Entry price", "قیمت ورود")}>{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" disabled={type === "MARKET"} placeholder={type === "MARKET" ? "Market" : "0.00"} value={entry} onChange={(e) => setEntry(e.target.value)} />}</Field>
              <Field label="Stop Loss">{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" value={sl} onChange={(e) => setSl(e.target.value)} placeholder="0.00" />}</Field>
              <Field label="Take Profit">{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" value={tp} onChange={(e) => setTp(e.target.value)} placeholder="0.00" />}</Field>
            </div>
            <dl className="grid grid-cols-2 gap-y-1.5 rounded-[12px] bg-surface-2 p-3 text-[12.5px]">
              <dt className="text-fg-3">{L("Risk amount", "مبلغ ریسک")}</dt><dd className="num text-end">{calc?.risk != null ? fmtNum(calc.risk) : "—"}</dd>
              <dt className="text-fg-3">{L("Est. margin", "مارجین تخمینی")}</dt><dd className="num text-end">{calc?.margin != null ? fmtNum(calc.margin) : "—"}</dd>
              <dt className="text-fg-3">{L("Est. spread cost", "هزینه اسپرد")}</dt><dd className="num text-end">{calc?.spread != null ? fmtNum(calc.spread) : "—"}</dd>
              <dt className="text-fg-3">{L("Commission (round trip)", "کمیسیون (رفت و برگشت)")}</dt><dd className="num text-end">{calc?.comm != null ? fmtNum(calc.comm) : "—"}</dd>
              <dt className="text-fg-3">{L("Risk / Reward", "ریسک به ریوارد")}</dt><dd className="num text-end">{calc?.rr ? `1 : ${fmtNum(calc.rr)}` : "—"}</dd>
            </dl>
            <p className="text-[11px] text-fg-3">{s?.exists ? `${L("From your saved contract spec", "از مشخصات قرارداد ذخیره‌شده")} (${s.verification}${s.account_currency ? ", " + s.account_currency : ""}).` : L("No contract spec saved for this symbol: estimates need contract size, tick size and tick value from your broker.", "مشخصات قرارداد این نماد ذخیره نشده است: تخمین‌ها به اندازه قرارداد، اندازه و ارزش تیک از بروکر نیاز دارند.")}</p>
            <Button size="lg" variant={side === "BUY" ? "buy" : "sell"} icon={isPaper ? <Send size={16} /> : <Lock size={16} />} disabledReason={blocker} onClick={submit}>{side} {vol} {sym}{isPaper ? ` · ${L("paper", "کاغذی")}` : ""}</Button>
            {last?.risk && !last.risk.ok && <Notice tone="neg">{L("Rejected by your risk policy:", "توسط سیاست ریسک رد شد:")} <span dir="ltr">{last.risk.violations?.join("; ")}</span></Notice>}
            {last?.risk?.notes?.map((n) => <Notice key={n} tone="teal"><span dir="auto">{n}</span></Notice>)}
            <Notice tone="warn" icon={<Lock size={15} className="mt-[2px] shrink-0" />}><div className="font-semibold text-warn">{L("Live trading locked", "معاملات واقعی قفل است")}</div><ul className="mt-1 list-disc ps-4 text-[12px]">{(liveReasons.length ? liveReasons : [L("Backend offline.", "Backend آفلاین است.")]).map((r) => <li key={r} dir="ltr" className="text-start">{r}</li>)}</ul></Notice>
          </div>
        </Card>
        <div className="grid content-start gap-3">
          <Card title={L("Open positions", "موقعیت‌های باز")} bodyClass="p-0">
            {(positions.data ?? []).length ? <DataTable caption="Open" rowKey={(r) => r.id} rows={positions.data ?? []} columns={[
              { key: "s", header: L("Symbol", "نماد"), render: (r) => <b>{r.symbol}</b> }, { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.side === "BUY" ? "pos" : "neg"}>{r.side}</Badge> },
              { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => r.volume }, { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => r.entry_price },
              { key: "sl", header: "SL", num: true, render: (r) => r.stop_loss ?? "—" }, { key: "tp", header: "TP", num: true, render: (r) => r.take_profit ?? "—" },
              { key: "p", header: "P&L", num: true, render: (r) => <>{r.unrealized_pnl != null ? <Delta v={Number(r.unrealized_pnl)} /> : "—"}{r.demo_derived && <DemoBadge className="ms-1" />}</> }]} /> : <StateView kind="empty" title={L("No open positions", "موقعیت بازی نیست")} />}
          </Card>
          <Card title={L("Order history", "تاریخچه سفارش‌ها")} bodyClass="p-0">
            {(orders.data ?? []).length ? <DataTable caption="Order history" pageSize={6} rowKey={(r) => r.id} rows={orders.data ?? []} columns={[
              { key: "c", header: L("Time", "زمان"), sort: (r) => r.created_at, render: (r) => <span className="num">{fmtDate(r.created_at)}</span> },
              { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.side === "BUY" ? "pos" : "neg"}>{r.side}</Badge> },
              { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => r.volume }, { key: "px", header: L("Price", "قیمت"), num: true, render: (r) => r.executed_price ?? r.requested_price ?? "—" },
              { key: "st", header: L("Status", "وضعیت"), render: (r) => <Badge tone={r.status === "FILLED" ? "pos" : r.status === "REJECTED" ? "neg" : "warn"}>{r.status}</Badge> }]} /> : <StateView kind="empty" title={L("No orders yet", "هنوز سفارشی نیست")} />}
          </Card>
        </div>
      </div>
    </div>
  );
}
