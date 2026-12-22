import { useState } from "react";
import { CheckCheck } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, PageHeader, Segmented, StateView } from "@/design-system/ui";
import { useApi } from "@/hooks/useApi";
import { useBackend } from "@/hooks/useBackend";
import { apiPost, type NotificationRow } from "@/services/api";
import { OfflineNotice } from "./common";

export default function Notifications() {
  const { L, t, fmtDate } = useI18n();
  const be = useBackend();
  const [f, setF] = useState("all");
  const q = f === "all" ? "" : f === "unread" ? "?unread_only=true" : `?category=${f}`;
  const items = useApi<NotificationRow[]>(be.status === "up" ? `/notifications${q}` : null, 15000);
  const kinds = ["all", "unread", "SIGNAL", "POSITION", "RISK", "EMERGENCY", "SYSTEM", "API"];
  const read = async (n: NotificationRow) => { if (!n.read) { await apiPost(`/notifications/${n.id}/read`, {}).catch(() => undefined); items.reload(); } };
  const all = async () => { await apiPost("/notifications/read-all", {}).catch(() => undefined); items.reload(); };
  const view = items.data ?? [];
  return (
    <div>
      <PageHeader demo={false} title={t("notifications")} actions={<Button icon={<CheckCheck size={15} />} onClick={all} disabledReason={be.status !== "up" ? L("Backend offline", "Backend آفلاین") : undefined}>{L("Mark all read", "علامت همه به‌عنوان خوانده‌شده")}</Button>} />
      <OfflineNotice />
      <Card bodyClass="p-0" title={<Segmented label="Filter" size="sm" value={f} onChange={setF} options={kinds.map((k) => ({ value: k, label: k.toLowerCase() }))} />}>
        {view.length ? <ul className="divide-y divide-line">{view.map((n) => (
          <li key={n.id}><button type="button" onClick={() => read(n)} className="flex w-full items-center gap-3 px-4 py-3 text-start hover:bg-surface-2">
            <span className={`h-2 w-2 shrink-0 rounded-full ${n.read ? "bg-transparent" : "bg-gold"}`} aria-label={n.read ? "read" : "unread"} />
            <div className="min-w-0 flex-1"><div className={`text-[13.5px] ${n.read ? "text-fg-2" : "font-semibold"}`} dir="auto">{n.title}</div>{n.body && <div className="truncate text-[12px] text-fg-3" dir="auto">{n.body}</div>}<div className="num text-[11.5px] text-fg-3">{fmtDate(n.created_at)}{n.telegram ? " · Telegram ✓" : ""}</div></div>
            <Badge tone={n.severity === "critical" ? "neg" : n.severity === "warning" ? "warn" : "teal"}>{n.category}</Badge>
          </button></li>))}</ul> : <StateView kind="empty" title={L("No notifications", "اعلانی نیست")} body={L("Signals, paper fills, stop/target events, risk rejections and emergency actions appear here.", "سیگنال‌ها، اجرای کاغذی، رخدادهای حد ضرر/سود، رد شدن توسط ریسک و اقدامات اضطراری اینجا نمایش داده می‌شوند.")} />}
      </Card>
    </div>
  );
}
