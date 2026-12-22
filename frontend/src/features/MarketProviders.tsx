import { useState } from "react";
import { RefreshCw } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Field, Notice, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { apiPost, type ProviderRow } from "@/services/api";

const STATUS_TONE: Record<string, "pos" | "warn" | "neg" | "neutral" | "teal"> = {
  CONNECTED: "pos", CONFIGURED: "teal", NOT_CONFIGURED: "neutral", DISABLED: "neutral",
  DEGRADED: "warn", BACKOFF: "warn", RATE_LIMITED: "warn", ERROR: "neg",
};

/** Provider status (Increment 2): configuration gaps, health, last update and back-off - nothing hidden. */
export function ProviderStatusCard({ online }: { online: boolean }) {
  const { L, fmtDate } = useI18n();
  const st = useApi<{ providers: ProviderRow[]; max_age_seconds: number }>(online ? "/market/providers" : null, 30000);
  const [busy, setBusy] = useState(false);
  const rows = st.data?.providers ?? [];
  const configured = rows.filter((p) => !p.missing_configuration.length).length;
  const refresh = async () => {
    setBusy(true);
    try {
      const r = await apiPost<{ stored: number; missing: string[] }>("/market/providers/refresh", {});
      toast({ kind: "success", title: L("Providers polled", "منابع بررسی شدند"), body: L(`${r.stored} new quote(s).`, `${r.stored} قیمت جدید.`) });
      st.reload();
    } catch (e) { toast({ kind: "warn", title: L("Poll failed", "بررسی ناموفق"), body: (e as Error).message }); }
    finally { setBusy(false); }
  };
  return (
    <Card title={L("Market data providers", "منابع داده بازار")} subtitle={L(`Quotes older than ${st.data?.max_age_seconds ?? 300}s are marked STALE and never used for paper fills.`, `قیمت‌های قدیمی‌تر از ${st.data?.max_age_seconds ?? 300} ثانیه «کهنه» علامت می‌خورند و برای اجرای کاغذی استفاده نمی‌شوند.`)}
      actions={<Button size="sm" icon={<RefreshCw size={14} />} disabledReason={!configured ? L("No provider has a key yet", "هنوز هیچ منبعی کلید ندارد") : busy ? L("Polling…", "در حال بررسی…") : undefined} onClick={refresh}>{L("Poll now", "بررسی اکنون")}</Button>} bodyClass="p-0">
      {!configured && <div className="px-4 pt-3"><Notice tone="warn">{L("No provider is configured (owner decision). Add an API key in Settings to enable one; until then quotes are MANUAL or DEMO.", "هیچ منبعی پیکربندی نشده است (تصمیم مالک). برای فعال‌سازی، کلید API را در تنظیمات وارد کنید؛ تا آن زمان قیمت‌ها دستی یا نمایشی‌اند.")}</Notice></div>}
      <DataTable caption="Providers" dense rowKey={(p) => p.id} rows={rows} pageSize={6} columns={[
        { key: "n", header: L("Provider", "منبع"), render: (p) => <div><div className="font-semibold">{p.name}</div><div className="text-[11px] text-fg-3">{p.market === "IRAN" ? L("Iran", "ایران") : L("Global", "جهانی")} · {p.delivery}</div></div> },
        { key: "s", header: L("Status", "وضعیت"), render: (p) => <Badge tone={STATUS_TONE[p.health.status] ?? "neutral"}>{p.health.status}</Badge> },
        { key: "m", header: L("Missing", "کمبود"), render: (p) => <span className="text-[12px] text-fg-3">{p.missing_configuration.join(", ") || "—"}</span> },
        { key: "sy", header: L("Symbols", "نمادها"), render: (p) => <span dir="ltr" className="num text-[11.5px] text-fg-2">{p.symbols.join(" ")}</span> },
        { key: "u", header: L("Last update", "آخرین به‌روزرسانی"), render: (p) => <span className="num text-[12px] text-fg-3">{p.last_update ? fmtDate(p.last_update) : "—"}</span> },
        { key: "e", header: L("Last error / retry", "آخرین خطا / تلاش بعدی"), render: (p) => <span dir="auto" className="text-[11.5px] text-fg-3" title={p.health.last_error ?? ""}>{p.health.last_error ? `${p.health.last_error.slice(0, 60)}${p.health.next_retry_at ? ` · ${L("retry", "تلاش")} ${fmtDate(p.health.next_retry_at)}` : ""}` : "—"}</span> },
        { key: "d", header: L("Docs / terms", "مستندات / شرایط"), render: (p) => <span className="text-[11.5px]">{p.docs_url && <a className="text-gold underline" href={p.docs_url} target="_blank" rel="noreferrer">docs</a>}{p.terms_url && <> · <a className="text-gold underline" href={p.terms_url} target="_blank" rel="noreferrer">terms</a></>}</span> },
      ]} />
    </Card>
  );
}

interface UnitRow { code: string; name_en: string; name_fa: string; gross_grams: string; fineness: string; pure_grams: string; source: string }

/** Explicit Iranian unit conversions (gram / mesghal / coins) - physical gold, never broker lots. */
export function IranUnitsCard({ online }: { online: boolean }) {
  const { L, lang, fmtNum } = useI18n();
  const units = useApi<{ units: UnitRow[] }>(online ? "/market/iran/units" : null);
  const [f, setF] = useState({ price: "", from_unit: "MESGHAL_705", to_unit: "GRAM_18K" });
  const [res, setRes] = useState<string | null>(null);
  const list = units.data?.units ?? [];
  const convert = async () => {
    try { const r = await apiPost<{ price: string }>("/market/iran/convert", f); setRes(r.price); }
    catch (e) { setRes(null); toast({ kind: "warn", title: L("Not converted", "تبدیل نشد"), body: (e as Error).message }); }
  };
  const sel = (k: "from_unit" | "to_unit") => (id: string) => (
    <select id={id} className={inputCls} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
      {list.map((u) => <option key={u.code} value={u.code}>{lang === "fa" ? u.name_fa : u.name_en}</option>)}
    </select>
  );
  return (
    <Card title={L("Iranian gold units", "واحدهای طلای ایران")} subtitle={L("Same price per gram of pure gold. These are physical units, not broker LOTs.", "بر مبنای قیمت یکسان هر گرم طلای خالص. این‌ها واحد فیزیکی‌اند، نه LOT بروکر.")}>
      <div className="grid gap-3 sm:grid-cols-4">
        <Field label={L("Price (IRR)", "قیمت (ریال)")}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} />}</Field>
        <Field label={L("From", "از")}>{sel("from_unit")}</Field>
        <Field label={L("To", "به")}>{sel("to_unit")}</Field>
        <div className="flex items-end"><Button variant="primary" disabledReason={!f.price ? L("Enter a price", "قیمت را وارد کنید") : undefined} onClick={convert}>{L("Convert", "تبدیل")}</Button></div>
      </div>
      {res && <p className="mt-2 text-[13px]">{L("Result", "نتیجه")}: <span dir="ltr" className="num font-semibold">{fmtNum(Number(res), 0)}</span> IRR</p>}
      <table className="mt-3 w-full text-[12px]">
        <thead><tr className="text-fg-3"><th className="text-start">{L("Unit", "واحد")}</th><th className="text-end">{L("Gross g", "وزن (گرم)")}</th><th className="text-end">{L("Fineness", "عیار")}</th><th className="text-end">{L("Pure g", "طلای خالص")}</th></tr></thead>
        <tbody>{list.map((u) => <tr key={u.code} title={u.source}><td>{lang === "fa" ? u.name_fa : u.name_en}</td><td dir="ltr" className="num text-end">{u.gross_grams}</td><td dir="ltr" className="num text-end">{u.fineness}</td><td dir="ltr" className="num text-end">{u.pure_grams}</td></tr>)}</tbody>
      </table>
    </Card>
  );
}
