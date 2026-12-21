import { Link2, Plus, RefreshCw } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Badge, Button, Card, DataTable, Delta, FutureButton, PageHeader } from "@/design-system/ui";
import { accounts } from "@/mocks/data";

export default function Accounts() {
  const { L, t, fmtMoney, fmtDate } = useI18n();
  const { prefs, set } = usePrefs();
  const tone = (s: string) => (s === "demo" ? "warn" : s === "manual" ? "teal" : "neg") as "warn" | "teal" | "neg";
  const m = (v: number, c: string) => fmtMoney(v, c, c === "USD" ? 2 : 0);
  return (
    <div>
      <PageHeader title={t("accounts")} subtitle={L("Credentials are never stored in the database — only an OS keychain reference.", "اطلاعات ورود هرگز در پایگاه داده ذخیره نمی‌شود — فقط ارجاع به Keychain سیستم‌عامل.")}
        actions={<><FutureButton icon={<RefreshCw size={15} />}>{L("Sync all", "همگام‌سازی")}</FutureButton><FutureButton variant="primary" icon={<Plus size={15} />}>{L("Add account", "افزودن حساب")}</FutureButton></>} />
      <div className="grid gap-3 md:grid-cols-3">
        {accounts.map((a) => (
          <Card key={a.id} title={a.alias} subtitle={`${a.type} · ${a.broker}`} demo actions={<Badge tone={tone(a.status)}>{a.status}</Badge>} className={a.id === prefs.accountId ? "ring-1 ring-gold" : ""}>
            <div className="num text-[22px] font-semibold" style={{ textAlign: "start" }}>{m(a.equity, a.ccy)}</div>
            <div className="text-[12px] text-fg-3">{L("Equity", "اکوئیتی")} · <span className="num">{a.number}</span></div>
            <div className="mt-3 flex gap-2">
              <Button size="sm" variant={a.id === prefs.accountId ? "primary" : "secondary"} onClick={() => set("accountId", a.id)}>{a.id === prefs.accountId ? L("Selected", "انتخاب‌شده") : L("Select", "انتخاب")}</Button>
              {a.status === "disconnected" && <FutureButton size="sm" icon={<Link2 size={14} />}>{L("Connect", "اتصال")}</FutureButton>}
            </div>
          </Card>
        ))}
      </div>
      <Card className="mt-3" title={L("All accounts", "همه حساب‌ها")} demo bodyClass="p-0">
        <DataTable caption="Accounts" rowKey={(r) => r.id} rows={accounts} columns={[
          { key: "b", header: L("Broker", "بروکر"), render: (r) => r.broker }, { key: "al", header: L("Alias", "نام مستعار"), render: (r) => <b>{r.alias}</b> },
          { key: "t", header: L("Type", "نوع"), render: (r) => <Badge>{r.type}</Badge> }, { key: "n", header: L("Number", "شماره"), render: (r) => <span className="num">{r.number}</span> },
          { key: "c", header: L("Currency", "ارز"), render: (r) => r.ccy }, { key: "bal", header: L("Balance", "موجودی"), num: true, render: (r) => m(r.balance, r.ccy) },
          { key: "eq", header: L("Equity", "اکوئیتی"), num: true, render: (r) => m(r.equity, r.ccy) }, { key: "mg", header: L("Margin", "مارجین"), num: true, render: (r) => m(r.margin, r.ccy) },
          { key: "fm", header: L("Free margin", "مارجین آزاد"), num: true, render: (r) => m(r.free, r.ccy) }, { key: "p", header: "P&L", num: true, render: (r) => <Delta v={r.pnl} /> },
          { key: "s", header: L("Connection", "اتصال"), render: (r) => <Badge tone={tone(r.status)}>{r.status}</Badge> },
          { key: "ls", header: L("Last sync", "آخرین همگام‌سازی"), render: (r) => <span className="num text-fg-3">{r.sync ? fmtDate(r.sync) : "—"}</span> },
        ]} />
      </Card>
    </div>
  );
}
