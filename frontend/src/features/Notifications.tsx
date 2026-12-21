import { useState } from "react";
import { CheckCheck } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, PageHeader, Segmented, StateView } from "@/design-system/ui";
import { notifications as seed } from "@/mocks/data";

export default function Notifications() {
  const { L, t, fmtDate, lang } = useI18n();
  const [items, setItems] = useState(seed);
  const [f, setF] = useState("all");
  const kinds = ["all", "unread", "signal", "risk", "broker", "feed", "api", "tp"];
  const view = items.filter((n) => f === "all" || (f === "unread" ? !n.read : n.kind === f));
  return (
    <div>
      <PageHeader title={t("notifications")} actions={<Button icon={<CheckCheck size={15} />} onClick={() => setItems((x) => x.map((n) => ({ ...n, read: true })))}>{L("Mark all read", "علامت همه به‌عنوان خوانده‌شده")}</Button>} />
      <Card demo bodyClass="p-0" title={<Segmented label="Filter" size="sm" value={f} onChange={setF} options={kinds.map((k) => ({ value: k, label: k }))} />}>
        {view.length ? <ul className="divide-y divide-line">{view.map((n) => (
          <li key={n.id}><button type="button" onClick={() => setItems((x) => x.map((y) => (y.id === n.id ? { ...y, read: true } : y)))} className="flex w-full items-center gap-3 px-4 py-3 text-start hover:bg-surface-2">
            <span className={`h-2 w-2 shrink-0 rounded-full ${n.read ? "bg-transparent" : "bg-gold"}`} aria-label={n.read ? "read" : "unread"} />
            <div className="min-w-0 flex-1"><div className={`text-[13.5px] ${n.read ? "text-fg-2" : "font-semibold"}`}>{n.title[lang]}</div><div className="num text-[11.5px] text-fg-3">{fmtDate(n.at)}</div></div>
            <Badge tone={n.sev === "warn" ? "warn" : n.sev === "success" ? "pos" : "teal"}>{n.kind}</Badge>
          </button></li>))}</ul> : <StateView kind="empty" />}
      </Card>
    </div>
  );
}
