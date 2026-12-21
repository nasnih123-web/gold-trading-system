import { useState } from "react";
import { LineChart, Pencil, StickyNote, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Delta, FutureButton, Modal, PageHeader, Tabs } from "@/design-system/ui";
import { accounts, positions, trades } from "@/mocks/data";

export default function Trades() {
  const { L, t, fmtNum, fmtDate } = useI18n();
  const nav = useNavigate();
  const [tab, setTab] = useState("open");
  const [detail, setDetail] = useState<(typeof positions)[number] | null>(null);
  return (
    <div>
      <PageHeader title={t("trades")} subtitle={L("All future actions will be reconciled with the broker's actual state before being shown as done.", "تمام عملیات آینده پیش از نمایش، با وضعیت واقعی بروکر تطبیق داده می‌شوند.")} />
      <Card bodyClass="p-0">
        <div className="px-4 pt-1"><Tabs label="Trades" value={tab} onChange={setTab} tabs={[{ value: "open", label: L("Open positions", "موقعیت‌های باز"), badge: <Badge>{positions.length}</Badge> }, { value: "closed", label: L("Closed trades", "معاملات بسته") }]} /></div>
        {tab === "open" ? (
          <DataTable caption="Open positions" rowKey={(r) => r.id} rows={positions} columns={[
            { key: "s", header: L("Symbol", "نماد"), sort: (r) => r.symbol, render: (r) => <b>{r.symbol}</b> },
            { key: "d", header: L("Direction", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
            { key: "v", header: L("Volume", "حجم"), num: true, render: (r) => fmtNum(r.vol) },
            { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => fmtNum(r.entry) },
            { key: "c", header: L("Current", "فعلی"), num: true, render: (r) => fmtNum(r.cur) },
            { key: "sl", header: "SL", num: true, render: (r) => fmtNum(r.sl) }, { key: "tp", header: "TP", num: true, render: (r) => fmtNum(r.tp) },
            { key: "p", header: L("Unrealized P&L", "سود/زیان باز"), num: true, sort: (r) => r.pnl, render: (r) => <Delta v={r.pnl} /> },
            { key: "cm", header: L("Commission", "کمیسیون"), num: true, render: (r) => fmtNum(r.comm) },
            { key: "o", header: L("Open time", "زمان باز"), sort: (r) => r.open, render: (r) => <span className="num">{fmtDate(r.open)}</span> },
            { key: "st", header: L("Strategy", "استراتژی"), render: (r) => <span className="text-fg-2">{r.strategy}</span> },
            { key: "a", header: L("Account", "حساب"), render: (r) => <span className="text-fg-3">{accounts.find((a) => a.id === r.account)?.alias}</span> },
            { key: "x", header: "", render: (r) => <Button size="sm" variant="ghost" onClick={() => setDetail(r)}>{L("Details", "جزئیات")}</Button> },
          ]} />
        ) : (
          <DataTable caption="Closed" rowKey={(r) => r.id} rows={trades} columns={[
            { key: "c", header: L("Closed", "بسته شده"), sort: (r) => r.closed, render: (r) => <span className="num">{fmtDate(r.closed)}</span> },
            { key: "s", header: L("Symbol", "نماد"), render: (r) => r.symbol }, { key: "d", header: L("Direction", "جهت"), render: (r) => <Badge tone={r.dir === "BUY" ? "pos" : "neg"}>{r.dir}</Badge> },
            { key: "e", header: L("Entry", "ورود"), num: true, render: (r) => fmtNum(r.entry) }, { key: "x", header: L("Exit", "خروج"), num: true, render: (r) => fmtNum(r.exit) },
            { key: "p", header: "P&L", num: true, sort: (r) => r.pnl, render: (r) => <Delta v={r.pnl} /> }, { key: "st", header: L("Strategy", "استراتژی"), render: (r) => r.strategy }]} />
        )}
      </Card>
      <Modal open={!!detail} onClose={() => setDetail(null)} title={`${detail?.symbol} ${detail?.dir} — ${L("position", "موقعیت")}`} width={560}>
        {detail && <>
          <dl className="grid grid-cols-2 gap-2 text-[13px]">
            {[["Entry", fmtNum(detail.entry)], ["Current", fmtNum(detail.cur)], ["SL", fmtNum(detail.sl)], ["TP", fmtNum(detail.tp)], ["Volume", fmtNum(detail.vol)], ["P&L", fmtNum(detail.pnl)]].map(([k, v]) => <div key={k} className="rounded-lg bg-surface-2 px-3 py-2"><dt className="text-[11px] text-fg-3">{k}</dt><dd className="num">{v}</dd></div>)}
          </dl>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button icon={<LineChart size={15} />} onClick={() => nav(`/chart?symbol=${detail.symbol}`)}>{L("Chart view", "نمایش نمودار")}</Button>
            <FutureButton icon={<Pencil size={15} />}>{L("Modify SL / TP", "ویرایش SL / TP")}</FutureButton>
            <FutureButton icon={<StickyNote size={15} />}>{L("Add note", "افزودن یادداشت")}</FutureButton>
            <FutureButton variant="danger">{L("Partial close", "بستن بخشی")}</FutureButton>
            <FutureButton variant="danger" icon={<X size={15} />}>{L("Close position", "بستن موقعیت")}</FutureButton>
          </div>
        </>}
      </Modal>
    </div>
  );
}
