import { useState } from "react";
import { Archive, Plus, RefreshCw, ShieldCheck } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Button, Card, DataTable, DemoBadge, Field, Modal, Notice, PageHeader, StateView, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { apiGet, apiPost, type AccountRow } from "@/services/api";
import { OfflineNotice, useAccounts } from "./common";

const TYPES = ["PAPER", "MANUAL", "MT5_DEMO", "MT5_LIVE", "IRAN_PLATFORM"] as const;

export default function Accounts() {
  const { L, t, fmtNum } = useI18n();
  const { prefs, set } = usePrefs();
  const accs = useAccounts();
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ alias: "", account_type: "PAPER", currency: "USD", broker: "", initial_balance: "1000", account_number_masked: "" });
  const create = async () => {
    try {
      const body: Record<string, unknown> = { alias: f.alias, account_type: f.account_type, currency: f.currency.toUpperCase(), broker: f.broker || null, account_number_masked: f.account_number_masked || null };
      if (f.account_type === "PAPER") body.initial_balance = f.initial_balance;
      const a = await apiPost<AccountRow>("/accounts", body);
      set("accountId", a.id); setOpen(false); accs.reload();
      toast({ kind: "success", title: L("Account created", "حساب ایجاد شد"), body: a.account_type === "PAPER" ? L("Virtual money - not real.", "پول مجازی - غیرواقعی.") : L("Record deposits in Deposits & Withdrawals.", "واریزها را در گردش مالی ثبت کنید.") });
    } catch (e) { toast({ kind: "warn", title: L("Not created", "ایجاد نشد"), body: (e as Error).message }); }
  };
  const reconcile = async (a: AccountRow) => {
    try {
      const r = await apiGet<{ consistent: boolean; issues: string[]; balance: string }>(`/accounts/${a.id}/reconcile`);
      toast({ kind: r.consistent ? "success" : "warn", title: r.consistent ? L("Reconciled: consistent", "تطبیق: سازگار") : L("Reconciliation found issues", "تطبیق مشکل یافت"), body: r.issues.join("; ") || `${L("Balance", "موجودی")} ${r.balance}` });
    } catch (e) { toast({ kind: "warn", title: L("Reconcile failed", "تطبیق ناموفق"), body: (e as Error).message }); }
  };
  const archive = async (a: AccountRow) => { await apiPost(`/accounts/${a.id}/archive`, {}).catch(() => undefined); accs.reload(); };
  const tn = (c: string) => (c === "SIMULATED" ? "teal" : c === "MANUAL" ? "neutral" : "warn") as "teal" | "neutral" | "warn";
  return (
    <div>
      <PageHeader demo={false} title={t("accounts")} subtitle={L("Paper accounts are simulated. Broker credentials are never stored in the database (OS keychain only); no broker is connected in this build.", "حساب‌های کاغذی شبیه‌سازی‌اند. اطلاعات ورود بروکر هرگز در پایگاه داده ذخیره نمی‌شود (فقط Keychain سیستم‌عامل)؛ در این نسخه بروکری متصل نیست.")}
        actions={<><Button icon={<RefreshCw size={15} />} onClick={accs.reload}>{L("Refresh", "به‌روزرسانی")}</Button><Button variant="primary" icon={<Plus size={15} />} disabledReason={!accs.online ? L("Backend offline", "Backend آفلاین") : undefined} onClick={() => setOpen(true)}>{L("Add account", "افزودن حساب")}</Button></>} />
      <OfflineNotice />
      {accs.online && !accs.list.length && !accs.loading && <StateView kind="empty" title={L("No accounts yet", "هنوز حسابی نیست")} body={L("Create a PAPER account to practise with simulated fills, or a MANUAL account to record a real account you trade elsewhere.", "یک حساب کاغذی برای تمرین با اجرای شبیه‌سازی‌شده، یا یک حساب دستی برای ثبت حسابی که جای دیگری معامله می‌کنید بسازید.")} action={<Button variant="primary" onClick={() => setOpen(true)}>{L("Add account", "افزودن حساب")}</Button>} />}
      <div className="grid gap-3 md:grid-cols-3">
        {accs.list.map((a) => (
          <Card key={a.id} title={a.alias} subtitle={`${a.account_type}${a.broker ? ` · ${a.broker}` : ""}`} actions={<Badge tone={tn(a.connection)}>{a.connection}</Badge>} className={a.id === (prefs.accountId || accs.selected?.id) ? "ring-1 ring-gold" : ""}>
            <div className="num text-[22px] font-semibold" style={{ textAlign: "start" }}>{a.equity != null ? fmtNum(Number(a.equity), 2) : "—"} <span className="text-[13px] text-fg-3">{a.currency}</span>{a.equity == null && <Badge tone="warn" className="ms-2">UNVERIFIED</Badge>}{a.demo_derived && <DemoBadge className="ms-2" />}</div>
            {a.demo_derived ? <p className="text-[11.5px] text-warn" dir="auto">{L("Derived from synthetic DEMO quotes - not a market result.", "برگرفته از قیمت‌های نمایشی (DEMO) - نتیجه بازار واقعی نیست.")}</p> : null}
            {a.equity == null && a.equity_problems?.length ? <p className="text-[11.5px] text-warn" dir="auto">{a.equity_problems.join("; ")}</p> : null}
            <div className="text-[12px] text-fg-3">{L("Equity", "اکوئیتی")} · {L("open positions", "موقعیت باز")}: <span className="num">{a.open_positions}</span> · {a.data_source}</div>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" variant={a.id === prefs.accountId ? "primary" : "secondary"} onClick={() => set("accountId", a.id)}>{a.id === prefs.accountId ? L("Selected", "انتخاب‌شده") : L("Select", "انتخاب")}</Button>
              <Button size="sm" icon={<ShieldCheck size={14} />} onClick={() => reconcile(a)}>{L("Reconcile", "تطبیق")}</Button>
              <Button size="sm" variant="ghost" icon={<Archive size={14} />} onClick={() => archive(a)}>{L("Archive", "بایگانی")}</Button>
            </div>
          </Card>
        ))}
      </div>
      {accs.list.length > 0 && <Card className="mt-3" title={L("All accounts", "همه حساب‌ها")} bodyClass="p-0">
        <DataTable caption="Accounts" rowKey={(r) => r.id} rows={accs.list} columns={[
          { key: "al", header: L("Alias", "نام مستعار"), render: (r) => <b>{r.alias}</b> }, { key: "t", header: L("Type", "نوع"), render: (r) => <Badge>{r.account_type}</Badge> },
          { key: "b", header: L("Broker", "بروکر"), render: (r) => r.broker ?? "—" }, { key: "n", header: L("Number", "شماره"), render: (r) => <span className="num">{r.account_number_masked ?? "—"}</span> },
          { key: "c", header: L("Currency", "ارز"), render: (r) => r.currency }, { key: "bal", header: L("Balance", "موجودی"), num: true, render: (r) => fmtNum(Number(r.balance), 2) },
          { key: "u", header: L("Unrealized", "سود/زیان باز"), num: true, render: (r) => (r.unrealized_pnl != null ? fmtNum(Number(r.unrealized_pnl), 2) : "—") },
          { key: "eq", header: L("Equity", "اکوئیتی"), num: true, render: (r) => <>{r.equity != null ? fmtNum(Number(r.equity), 2) : "—"}{r.demo_derived && <DemoBadge className="ms-1" />}</> },
          { key: "s", header: L("Connection", "اتصال"), render: (r) => <Badge tone={tn(r.connection)}>{r.connection}</Badge> },
          { key: "m", header: L("Margin", "مارجین"), render: () => <span className="text-fg-3">{L("needs broker", "نیازمند بروکر")}</span> },
        ]} />
      </Card>}
      <Modal open={open} onClose={() => setOpen(false)} title={L("Add account", "افزودن حساب")} footer={<><Button variant="ghost" onClick={() => setOpen(false)}>{t("cancel")}</Button><Button variant="primary" disabledReason={!f.alias.trim() ? L("Enter an alias", "نام مستعار را وارد کنید") : undefined} onClick={create}>{L("Create", "ایجاد")}</Button></>}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={L("Alias", "نام مستعار")}>{(id) => <input id={id} className={inputCls} value={f.alias} onChange={(e) => setF({ ...f, alias: e.target.value })} />}</Field>
          <Field label={L("Type", "نوع")}>{(id) => <select id={id} className={inputCls} value={f.account_type} onChange={(e) => setF({ ...f, account_type: e.target.value })}>{TYPES.map((x) => <option key={x}>{x}</option>)}</select>}</Field>
          <Field label={L("Currency", "ارز")}>{(id) => <input id={id} className={inputCls} value={f.currency} onChange={(e) => setF({ ...f, currency: e.target.value.toUpperCase() })} />}</Field>
          {f.account_type === "PAPER" ? <Field label={L("Virtual starting balance", "موجودی مجازی اولیه")}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} value={f.initial_balance} onChange={(e) => setF({ ...f, initial_balance: e.target.value })} />}</Field>
            : <Field label={L("Broker", "بروکر")}>{(id) => <input id={id} className={inputCls} value={f.broker} onChange={(e) => setF({ ...f, broker: e.target.value })} />}</Field>}
          {f.account_type !== "PAPER" && <Field label={L("Masked number (e.g. ****123)", "شماره ماسک‌شده (مثلاً ****123)")}>{(id) => <input id={id} className={inputCls} value={f.account_number_masked} onChange={(e) => setF({ ...f, account_number_masked: e.target.value })} />}</Field>}
        </div>
        {f.account_type !== "PAPER" && f.account_type !== "MANUAL" && <div className="mt-3"><Notice tone="warn">{L("This creates a record only. Live orders are refused: live trading is off and this build has no live order adapter.", "این فقط یک رکورد می‌سازد. سفارش واقعی رد می‌شود: معاملات واقعی خاموش است و این نسخه رابط سفارش واقعی ندارد.")}</Notice></div>}
      </Modal>
    </div>
  );
}
