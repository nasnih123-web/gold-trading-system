import { useState } from "react";
import { BadgeCheck, Plus } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Field, Modal, Notice, PageHeader, StateView, Tabs, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { apiPost, type LedgerRow } from "@/services/api";
import { OfflineNotice, useAccounts } from "./common";

const VT = { CONFIRMED: "pos", MANUALLY_ENTERED: "neutral", UNVERIFIED: "warn", SYNCHRONIZED: "teal" } as Record<string, "pos" | "neutral" | "warn" | "teal">;

export default function Funds() {
  const { L, t, fmtNum, fmtDate } = useI18n();
  const accs = useAccounts();
  const [tab, setTab] = useState("all");
  const [add, setAdd] = useState(false);
  const [f, setF] = useState({ account_id: "", entry_type: "DEPOSIT", amount: "", occurred_at: "", reference: "", payment_method: "", provider: "", note: "" });
  const map: Record<string, string> = { deposit: "DEPOSIT", withdrawal: "WITHDRAWAL", pnl: "TRADE_PNL", adjustment: "ADJUSTMENT" };
  const q = tab === "all" ? "" : `?entry_type=${map[tab]}`;
  const ledger = useApi<LedgerRow[]>(accs.online ? `/ledger${q}` : null);
  const alias = (id: string) => accs.list.find((a) => a.id === id)?.alias ?? "—";
  const save = async () => {
    const acc = f.account_id || accs.selected?.id;
    if (!acc) return;
    try {
      await apiPost(`/accounts/${acc}/ledger`, { entry_type: f.entry_type, amount: f.amount, occurred_at: f.occurred_at ? new Date(f.occurred_at).toISOString() : null,
        reference: f.reference || null, payment_method: f.payment_method || null, provider: f.provider || null, note: f.note || null });
      setAdd(false); ledger.reload(); accs.reload();
      toast({ kind: "success", title: L("Recorded", "ثبت شد"), body: L("Recorded as Manually Entered. No money was moved.", "به‌صورت «ورود دستی» ثبت شد. هیچ پولی جابه‌جا نشد.") });
    } catch (e) { toast({ kind: "warn", title: L("Not recorded", "ثبت نشد"), body: (e as Error).message }); }
  };
  const confirm = async (r: LedgerRow) => { await apiPost(`/ledger/${r.id}/confirm`, {}).catch((e) => toast({ kind: "warn", title: String(e.message) })); ledger.reload(); };
  const rows = ledger.data ?? [];
  return (
    <div>
      <PageHeader demo={false} title={t("funds")} subtitle={L("Reporting only. Funds stay with your broker/provider; this app never moves money.", "فقط گزارش. سرمایه نزد بروکر/ارائه‌دهنده می‌ماند؛ این نرم‌افزار هرگز پول جابه‌جا نمی‌کند.")}
        actions={<Button variant="primary" icon={<Plus size={15} />} disabledReason={!accs.online ? L("Backend offline", "Backend آفلاین") : !accs.list.length ? L("Create an account first", "ابتدا یک حساب بسازید") : undefined} onClick={() => setAdd(true)}>{L("Record manual entry", "ثبت دستی")}</Button>} />
      <OfflineNotice />
      <div className="mb-3"><Notice tone="gold">{L("Not a wallet, broker or payment processor. Manual entries are “Manually Entered” until you confirm them against your broker statement; paper entries are simulated and “Unverified”. Synchronized entries need a broker connector (not configured).", "این نرم‌افزار کیف پول، بروکر یا پردازشگر پرداخت نیست. ورودی‌های دستی تا وقتی با صورت‌حساب بروکر تأیید نکنید «ورود دستی» هستند؛ ورودی‌های کاغذی شبیه‌سازی‌شده و «تأییدنشده»‌اند. ورودی همگام‌شده نیازمند اتصال بروکر است (پیکربندی نشده).")}</Notice></div>
      <Card bodyClass="p-0" title={L("Transactions", "تراکنش‌ها")}>
        <div className="px-4 pt-1"><Tabs label="Funds" value={tab} onChange={setTab} tabs={[{ value: "all", label: L("Transaction History", "تاریخچه تراکنش") }, { value: "deposit", label: L("Deposits", "واریزها") }, { value: "withdrawal", label: L("Withdrawals", "برداشت‌ها") }, { value: "pnl", label: L("Trading P&L", "سود/زیان معاملات") }, { value: "adjustment", label: L("Adjustments", "تعدیلات") }]} /></div>
        {rows.length ? <DataTable caption="Transactions" rowKey={(r) => r.id} rows={rows} columns={[
          { key: "d", header: L("Date", "تاریخ"), sort: (r) => r.occurred_at, render: (r) => <span className="num">{fmtDate(r.occurred_at)}</span> },
          { key: "ty", header: L("Type", "نوع"), render: (r) => <Badge tone={r.entry_type === "DEPOSIT" ? "pos" : r.entry_type === "WITHDRAWAL" ? "neg" : "neutral"}>{r.entry_type}</Badge> },
          { key: "ac", header: L("Account", "حساب"), render: (r) => alias(r.account_id) },
          { key: "a", header: L("Amount", "مبلغ"), num: true, sort: (r) => Number(r.amount), render: (r) => <span className={Number(r.amount) >= 0 ? "pos" : "neg"}>{fmtNum(Number(r.amount), 2)}</span> },
          { key: "c", header: L("Currency", "ارز"), render: (r) => r.currency },
          { key: "m", header: L("Method", "روش"), render: (r) => r.payment_method ?? "—" }, { key: "p", header: L("Provider", "ارائه‌دهنده"), render: (r) => r.provider ?? "—" },
          { key: "r", header: L("Reference", "شناسه"), render: (r) => <span className="num text-fg-3">{r.reference ?? "—"}</span> },
          { key: "src", header: L("Data source", "منبع داده"), render: (r) => <Badge tone={r.data_source === "PAPER" ? "teal" : "neutral"}>{r.data_source}</Badge> },
          { key: "v", header: L("Verification", "تأیید"), render: (r) => <Badge tone={VT[r.verification] ?? "neutral"}>{r.verification}</Badge> },
          { key: "x", header: "", render: (r) => r.data_source === "MANUAL" && r.verification !== "CONFIRMED" ? <Button size="sm" variant="ghost" icon={<BadgeCheck size={14} />} onClick={() => confirm(r)}>{L("Confirm", "تأیید")}</Button> : null },
        ]} /> : <StateView kind="empty" title={L("No transactions", "تراکنشی نیست")} body={accs.online ? L("Record deposits/withdrawals you made at your broker, or trade on a paper account.", "واریز/برداشت‌هایی که نزد بروکر انجام داده‌اید را ثبت کنید یا روی حساب کاغذی معامله کنید.") : undefined} />}
      </Card>
      <Modal open={add} onClose={() => setAdd(false)} title={L("Record a manual entry", "ثبت ورودی دستی")} footer={<><Button variant="ghost" onClick={() => setAdd(false)}>{t("cancel")}</Button><Button variant="primary" disabledReason={!(Number(f.amount) > 0) ? L("Enter a positive amount", "مبلغ مثبت وارد کنید") : undefined} onClick={save}>{L("Record", "ثبت")}</Button></>}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={L("Account", "حساب")}>{(id) => <select id={id} className={inputCls} value={f.account_id || accs.selected?.id || ""} onChange={(e) => setF({ ...f, account_id: e.target.value })}>{accs.list.map((a) => <option key={a.id} value={a.id}>{a.alias} ({a.currency})</option>)}</select>}</Field>
          <Field label={L("Type", "نوع")}>{(id) => <select id={id} className={inputCls} value={f.entry_type} onChange={(e) => setF({ ...f, entry_type: e.target.value })}><option value="DEPOSIT">Deposit</option><option value="WITHDRAWAL">Withdrawal</option><option value="ADJUSTMENT">Adjustment</option></select>}</Field>
          <Field label={L("Amount", "مبلغ")}>{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} />}</Field>
          <Field label={L("Date", "تاریخ")}>{(id) => <input id={id} type="date" className={inputCls} value={f.occurred_at} onChange={(e) => setF({ ...f, occurred_at: e.target.value })} />}</Field>
          <Field label={L("Reference", "شناسه")}>{(id) => <input id={id} className={inputCls} value={f.reference} onChange={(e) => setF({ ...f, reference: e.target.value })} />}</Field>
          <Field label={L("Payment method", "روش پرداخت")}>{(id) => <input id={id} className={inputCls} value={f.payment_method} onChange={(e) => setF({ ...f, payment_method: e.target.value })} />}</Field>
          <Field label={L("Provider", "ارائه‌دهنده")}>{(id) => <input id={id} className={inputCls} value={f.provider} onChange={(e) => setF({ ...f, provider: e.target.value })} />}</Field>
          <Field label={L("Note", "یادداشت")}>{(id) => <input id={id} className={inputCls} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} />}</Field>
        </div>
      </Modal>
    </div>
  );
}
