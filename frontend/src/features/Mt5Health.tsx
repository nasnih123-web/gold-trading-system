import { RefreshCw } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Notice } from "@/design-system/ui";

/** Increment 7: read-only MT5 connection health. CONNECTED is shown only after a validated terminal/account response. */
export interface Mt5Health {
  status: string; detail?: string | null; read_only: boolean; validated_at: string | null; last_successful_sync: string | null;
  last_successful_sync_source?: string | null; stale_after_seconds?: number; last_error: { code: string; message: string; at: string } | null;
  terminal: { connected: boolean; build: number | null; name: string | null; company: string | null } | null;
  account: { login_masked: string; server: string; currency: string | null; leverage: number | null; trade_mode: string } | null;
  reconnect_attempts: number; next_attempt_at?: string | null;
}

const TONE: Record<string, "pos" | "warn" | "neg" | "neutral"> = { CONNECTED: "pos", DISCONNECTED: "warn", ERROR: "neg", NOT_AVAILABLE: "neutral", NOT_CONFIGURED: "neutral" };

export function Mt5HealthPanel({ h, onRefresh }: { h: Mt5Health | null; onRefresh?: () => void }) {
  const { L, fmtDate } = useI18n();
  if (!h) return <p className="text-[12px] text-fg-3">{L("Health not loaded.", "سلامت اتصال بارگذاری نشده است.")}</p>;
  const t = (v: string | null | undefined) => (v ? fmtDate(new Date(v)) : "—");
  return (
    <div className="grid gap-2 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={TONE[h.status] ?? "neutral"}>{h.status}</Badge>
        <Badge tone="teal">{L("read-only", "فقط‌خواندنی")}</Badge>
        {h.account && <Badge tone={h.account.trade_mode === "REAL" ? "warn" : "neutral"}>{h.account.trade_mode}</Badge>}
        {onRefresh && <Button size="sm" variant="ghost" icon={<RefreshCw size={14} />} onClick={onRefresh}>{L("Check now", "بررسی اکنون")}</Button>}
      </div>
      <div className="grid grid-cols-2 gap-2 text-[12.5px] md:grid-cols-3">
        <div><span className="text-fg-3">{L("Last successful sync", "آخرین همگام‌سازی موفق")}: </span>{t(h.last_successful_sync)}</div>
        <div><span className="text-fg-3">{L("Validated", "اعتبارسنجی")}: </span>{t(h.validated_at)}</div>
        <div><span className="text-fg-3">{L("Reconnect attempts", "تلاش اتصال مجدد")}: </span>{h.reconnect_attempts}</div>
        {h.account && <div dir="ltr"><span className="text-fg-3">Account: </span>{h.account.login_masked} · {h.account.server} · {h.account.currency} · 1:{h.account.leverage}</div>}
        {h.terminal && <div dir="ltr"><span className="text-fg-3">Terminal: </span>{h.terminal.name} build {h.terminal.build} · {h.terminal.connected ? "connected" : "offline"}</div>}
      </div>
      {h.last_successful_sync_source && <p className="text-[11.5px] text-fg-3">{L("Last sync is from before this app session.", "آخرین همگام‌سازی مربوط به پیش از این نشست برنامه است.")}</p>}
      {h.last_error && <Notice tone="neg"><span dir="ltr">{h.last_error.code}: {h.last_error.message}</span> · {t(h.last_error.at)}</Notice>}
    </div>
  );
}
