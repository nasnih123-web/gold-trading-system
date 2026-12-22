import { useState } from "react";
import { LineChart, Pencil, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Delta, DemoBadge, Field, Modal, PageHeader, StateView, Tabs, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { apiPost, apiPut, type OrderRow, type PositionRow } from "@/services/api";
import { OfflineNotice, useAccounts } from "./common";

export default function Trades() {
  const { L, t, fmtDate } = useI18n();
  const nav = useNavigate();
  const accs = useAccounts();
  const [tab, setTab] = useState("open");
  const [detail, setDetail] = useState<PositionRow | null>(null);
  const [mod, setMod] = useState({ stop_loss: "", take_profit: "", note: "" });
  const open = useApi<PositionRow[]>(accs.online ? "/execution/positions?status=OPEN" : null, 5000);
  const closed = useApi<PositionRow[]>(accs.online && tab === "closed" ? "/execution/positions?status=CLOSED" : null);
  const orders = useApi<OrderRow[]>(accs.online && tab === "orders" ? "/execution/orders" : null, 5000);
  const refresh = () => { open.reload(); closed.reload(); orders.reload(); };
  const close = async (p: PositionRow) => {
    try { const r = await apiPost<PositionRow>(`/execution/positions/${p.id}/close`, {}); toast({ kind: "success", title: L("Paper position closed", "موقعیت کاغذی بسته شد"), body: `P&L ${r.realized_pnl}` }); setDetail(null); refresh(); }
    catch (e) { toast({ kind: "warn", title: L("Not closed", "بسته نشد"), body: (e as Error).message }); }
  };
  const modify = async () => {
    if (!detail) return;
    try { await apiPut(`/execution/positions/${detail.id}`, { stop_loss: mod.stop_loss || null, take_profit: mod.take_profit || null, note: mod.note || null }); toast({ kind: "success", title: L("Updated", "به‌روز شد") }); setDetail(null); refresh(); }
    catch (e) { toast({ kind: "warn", title: L("Not updated", "به‌روز نشد"), body: (e as Error).message }); }
  };
  const cancel = async (o: OrderRow) => { await apiPost(`/execution/orders/${o.id}/cancel`, {}).catch((e) => toast({ kind: "warn", title: String(e.message) })); refresh(); };
  const side = (s: string) => <Badge tone={s === "BUY" ? "pos" : "neg"}>{s}</Badge>;
  return (
    <div>
      <PageHeader demo={false} title={t("trades")} subtitle={L("Paper positions (simulated fills on MANUAL or labelled DEMO quotes). Live positions need a broker connector; reconciliation runs per account.", "موقعیت‌های کاغذی (اجرای شبیه‌سازی‌شده روی قیمت دستی یا نمایشیِ برچسب‌دار). موقعیت واقعی نیازمند اتصال بروکر است؛ تطبیق برای هر حساب انجام می‌شود.")} />
      <OfflineNotice />
      <Card bodyClass="p-0">
        <div className="px-4 pt-1"><Tabs label="Trades" value={tab} onChange={setTab} tabs={[{ value: "open", label: L("Open positions", "موقعیت‌های باز"), badge: <Badge>{open.data?.length ?? 0}</Badge> }, { value: "orders", label: L("Orders", "سفارش‌ها") }, { value: "closed", label: L("Closed trades", "معاملات بسته") }]} /></div>
        {tab === "open" && ((open.data ?? []).length ? <DataTable caption="Open positions" rowKey={(r) => r.id} rows={open.data ?? []} columns={[
          { key: "s", header: L("Symbol", "نماد"), sort: (r) => r.symbol, render: (r) => <b>{r.symbol}</b> }, { key: "d", header: L("Direction", "جهت"), render: (r) => side(r.side) },
          { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => r.volume }, { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => r.entry_price },
          { key: "sl", header: "SL", num: true, render: (r) => r.stop_loss ?? "—" }, { key: "tp", header: "TP", num: true, render: (r) => r.take_profit ?? "—" },
          { key: "p", header: L("Unrealized P&L", "سود/زیان باز"), num: true, sort: (r) => Number(r.unrealized_pnl ?? 0), render: (r) => <>{r.unrealized_pnl != null ? <Delta v={Number(r.unrealized_pnl)} /> : "—"}{r.demo_derived && <DemoBadge className="ms-1" />}</> },
          { key: "cm", header: L("Commission", "کمیسیون"), num: true, render: (r) => r.commission },
          { key: "o", header: L("Open time", "زمان باز"), sort: (r) => r.opened_at, render: (r) => <span className="num">{fmtDate(r.opened_at)}</span> },
          { key: "a", header: L("Account", "حساب"), render: (r) => <span className="text-fg-3">{r.account_alias} <Badge tone="teal">{r.mode}</Badge></span> },
          { key: "x", header: "", render: (r) => <Button size="sm" variant="ghost" onClick={() => { setDetail(r); setMod({ stop_loss: r.stop_loss ?? "", take_profit: r.take_profit ?? "", note: "" }); }}>{L("Manage", "مدیریت")}</Button> },
        ]} /> : <StateView kind="empty" title={L("No open positions", "موقعیت بازی نیست")} body={L("Place a paper order on the Trading Desk.", "از میز معاملات یک سفارش کاغذی ثبت کنید.")} />)}
        {tab === "orders" && ((orders.data ?? []).length ? <DataTable caption="Orders" rowKey={(r) => r.id} rows={orders.data ?? []} columns={[
          { key: "t", header: L("Time", "زمان"), sort: (r) => r.created_at, render: (r) => <span className="num">{fmtDate(r.created_at)}</span> },
          { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Side", "جهت"), render: (r) => side(r.side) }, { key: "ty", header: L("Type", "نوع"), render: (r) => r.order_type },
          { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => r.volume }, { key: "px", header: L("Price", "قیمت"), num: true, render: (r) => r.executed_price ?? r.requested_price ?? "—" },
          { key: "st", header: L("Status", "وضعیت"), render: (r) => <Badge tone={r.status === "FILLED" ? "pos" : r.status === "REJECTED" ? "neg" : r.status === "PENDING" ? "warn" : "neutral"}>{r.status}</Badge> },
          { key: "r", header: L("Reason", "علت"), render: (r) => <span className="text-[12px] text-fg-3" dir="auto">{r.reason ?? ""}</span> },
          { key: "k", header: L("Idempotency key", "کلید یکتایی"), render: (r) => <span className="num text-[11px] text-fg-3">{r.idempotency_key}</span> },
          { key: "x", header: "", render: (r) => r.status === "PENDING" ? <Button size="sm" variant="ghost" onClick={() => cancel(r)}>{t("cancel")}</Button> : null },
        ]} /> : <StateView kind="empty" title={L("No orders", "سفارشی نیست")} />)}
        {tab === "closed" && ((closed.data ?? []).length ? <DataTable caption="Closed" rowKey={(r) => r.id} rows={closed.data ?? []} columns={[
          { key: "c", header: L("Closed", "بسته شده"), sort: (r) => r.closed_at ?? "", render: (r) => <span className="num">{r.closed_at ? fmtDate(r.closed_at) : "—"}</span> },
          { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Direction", "جهت"), render: (r) => side(r.side) },
          { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => r.entry_price }, { key: "x", header: L("Exit", "خروج"), num: true, render: (r) => r.close_price ?? "—" },
          { key: "p", header: "P&L", num: true, sort: (r) => Number(r.realized_pnl ?? 0), render: (r) => <><Delta v={Number(r.realized_pnl ?? 0)} />{r.demo_derived && <DemoBadge className="ms-1" />}</> },
          { key: "rs", header: L("Reason", "علت"), render: (r) => <Badge>{r.close_reason ?? "—"}</Badge> }]} /> : <StateView kind="empty" title={L("No closed trades", "معامله بسته‌ای نیست")} />)}
      </Card>
      <Modal open={!!detail} onClose={() => setDetail(null)} title={`${detail?.symbol} ${detail?.side} — ${L("paper position", "موقعیت کاغذی")}`} width={560}>
        {detail && <>
          <dl className="grid grid-cols-3 gap-2 text-[13px]">
            {[["Entry", detail.entry_price], ["Volume", detail.volume], ["P&L", detail.unrealized_pnl ?? "—"]].map(([k, v]) => <div key={k} className="rounded-lg bg-surface-2 px-3 py-2"><dt className="text-[11px] text-fg-3">{k}</dt><dd className="num">{v}</dd></div>)}
          </dl>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Field label="Stop Loss">{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} value={mod.stop_loss} onChange={(e) => setMod({ ...mod, stop_loss: e.target.value })} />}</Field>
            <Field label="Take Profit">{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} value={mod.take_profit} onChange={(e) => setMod({ ...mod, take_profit: e.target.value })} />}</Field>
            <div className="col-span-2"><Field label={L("Note", "یادداشت")}>{(id) => <input id={id} className={inputCls} value={mod.note} onChange={(e) => setMod({ ...mod, note: e.target.value })} />}</Field></div>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button icon={<LineChart size={15} />} onClick={() => nav(`/chart?symbol=${detail.symbol}`)}>{L("Chart view", "نمایش نمودار")}</Button>
            <Button icon={<Pencil size={15} />} onClick={modify}>{L("Save SL / TP / note", "ذخیره SL / TP / یادداشت")}</Button>
            <Button variant="danger" icon={<X size={15} />} onClick={() => close(detail)}>{L("Close position", "بستن موقعیت")}</Button>
          </div>
          <p className="mt-2 text-[11.5px] text-fg-3">{L("Partial close is not supported yet (one position per fill).", "بستن بخشی هنوز پشتیبانی نمی‌شود.")}</p>
        </>}
      </Modal>
    </div>
  );
}
