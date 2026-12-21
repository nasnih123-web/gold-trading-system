import { useState } from "react";
import { Plus } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Field, Modal, Notice, PageHeader, Tabs, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { funds, trades } from "@/mocks/data";

export default function Funds() {
  const { L, t, fmtMoney, fmtDate } = useI18n();
  const [tab, setTab] = useState("all");
  const [add, setAdd] = useState(false);
  const rows = tab === "all" ? funds : funds.filter((f) => f.type === tab);
  const vt = (v: string) => (v === "confirmed" ? "pos" : v === "unverified" ? "warn" : "neutral") as "pos" | "warn" | "neutral";
  return (
    <div>
      <PageHeader title={t("funds")} subtitle={L("Reporting only. Funds stay with your broker/provider; this app never moves money.", "فقط گزارش. سرمایه نزد بروکر/ارائه‌دهنده می‌ماند؛ این نرم‌افزار هرگز پول جابه‌جا نمی‌کند.")}
        actions={<Button variant="primary" icon={<Plus size={15} />} onClick={() => setAdd(true)}>{L("Record manual entry", "ثبت دستی")}</Button>} />
      <div className="mb-3"><Notice tone="gold">{L("Not a wallet, broker or payment processor. Manual entries are labelled “Manually Entered” and “Unverified” until reconciled with a synchronized source.", "این نرم‌افزار کیف پول، بروکر یا پردازشگر پرداخت نیست. ورودی‌های دستی تا تطبیق با منبع همگام‌شده «دستی» و «تأییدنشده» برچسب می‌خورند.")}</Notice></div>
      <Card bodyClass="p-0" demo title={L("Transactions", "تراکنش‌ها")}>
        <div className="px-4 pt-1"><Tabs label="Funds" value={tab} onChange={setTab} tabs={[{ value: "all", label: L("Transaction History", "تاریخچه تراکنش") }, { value: "deposit", label: L("Deposits", "واریزها") }, { value: "withdrawal", label: L("Withdrawals", "برداشت‌ها") }, { value: "pnl", label: L("Trading P&L", "سود/زیان معاملات") }, { value: "adjustment", label: L("Adjustments", "تعدیلات") }]} /></div>
        {tab === "pnl" ? (
          <DataTable caption="Trading P&L" rowKey={(r) => r.id} rows={trades} columns={[
            { key: "d", header: L("Date", "تاریخ"), render: (r) => <span className="num">{fmtDate(r.closed)}</span> }, { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol },
            { key: "a", header: L("Amount", "مبلغ"), num: true, render: (r) => <span className={r.pnl >= 0 ? "pos" : "neg"}>{fmtMoney(r.pnl)}</span> }, { key: "src", header: L("Source", "منبع"), render: () => <Badge tone="warn">DEMO</Badge> }]} />
        ) : (
          <DataTable caption="Transactions" rowKey={(r) => r.id} rows={rows} columns={[
            { key: "ty", header: L("Type", "نوع"), render: (r) => <Badge tone={r.type === "deposit" ? "pos" : r.type === "withdrawal" ? "neg" : "neutral"}>{r.type}</Badge> },
            { key: "a", header: L("Amount", "مبلغ"), num: true, sort: (r) => r.amount, render: (r) => fmtMoney(r.amount, r.ccy, r.ccy === "USD" ? 2 : 0) },
            { key: "c", header: L("Currency", "ارز"), render: (r) => r.ccy }, { key: "d", header: L("Date", "تاریخ"), sort: (r) => r.at, render: (r) => <span className="num">{fmtDate(r.at)}</span> },
            { key: "m", header: L("Method", "روش"), render: (r) => r.method }, { key: "p", header: L("Provider", "ارائه‌دهنده"), render: (r) => r.provider },
            { key: "st", header: L("Status", "وضعیت"), render: (r) => <Badge tone={r.status === "synced" ? "teal" : "neutral"}>{r.status === "synced" ? "Synchronized" : "Manually Entered"}</Badge> },
            { key: "r", header: L("Reference", "شناسه"), render: (r) => <span className="num text-fg-3">{r.ref}</span> }, { key: "src", header: L("Data source", "منبع داده"), render: (r) => r.source },
            { key: "v", header: L("Verification", "تأیید"), render: (r) => <Badge tone={vt(r.verify)}>{r.verify === "confirmed" ? "Confirmed" : "Unverified"}</Badge> },
          ]} />
        )}
      </Card>
      <Modal open={add} onClose={() => setAdd(false)} title={L("Record a manual entry", "ثبت ورودی دستی")} footer={<><Button variant="ghost" onClick={() => setAdd(false)}>{t("cancel")}</Button><Button variant="primary" onClick={() => { setAdd(false); toast({ kind: "info", title: L("Recorded locally as Unverified (demo)", "به‌صورت محلی و تأییدنشده ثبت شد (نمایشی)"), body: L("Database persistence arrives in Phase 1. No money was moved.", "ذخیره در پایگاه داده در فاز یک. هیچ پولی جابه‌جا نشد.") }); }}>{L("Record", "ثبت")}</Button></>}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={L("Type", "نوع")}>{(id) => <select id={id} className={inputCls}><option>Deposit</option><option>Withdrawal</option><option>Adjustment</option></select>}</Field>
          <Field label={L("Amount", "مبلغ")}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" />}</Field>
          <Field label={L("Currency", "ارز")}>{(id) => <select id={id} className={inputCls}><option>USD</option><option>IRR</option></select>}</Field>
          <Field label={L("Date", "تاریخ")}>{(id) => <input id={id} type="date" className={inputCls} />}</Field>
          <Field label={L("Reference", "شناسه")}>{(id) => <input id={id} className={inputCls} />}</Field>
          <Field label={L("Provider", "ارائه‌دهنده")}>{(id) => <input id={id} className={inputCls} />}</Field>
        </div>
      </Modal>
    </div>
  );
}
