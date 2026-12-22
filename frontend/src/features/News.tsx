import { useMemo, useState } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Notice, PageHeader, Segmented, StateView, Switch, Tabs } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { useBackend } from "@/hooks/useBackend";
import { apiPost, apiPut, type CalendarEventRow, type NewsItemRow, type NewsSourceRow } from "@/services/api";
import { OfflineNotice, ProvenanceBadge } from "./common";

const IMPACT_TONE = { HIGH: "neg", MEDIUM: "warn", LOW: "neutral" } as const;
const FRESH_TONE: Record<string, "pos" | "neutral" | "warn"> = { NEW: "pos", RECENT: "neutral", OLD: "neutral", UNDATED: "warn", FUTURE_DATED: "warn" };

function startOfDayUtc(d: Date) { return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate())); }

/** Calendar table: event time shown in the user's locale (Jalali in Persian); stored times are UTC. */
export function CalendarTable({ events }: { events: CalendarEventRow[] }) {
  const { L, fmtDate } = useI18n();
  return (
    <DataTable caption="Economic calendar" dense pageSize={15} rowKey={(e) => e.id} rows={events}
      empty={<StateView kind="empty" title={L("No events in this range", "رویدادی در این بازه نیست")} body={L("Enable an official schedule source or add a calendar key.", "یک منبع رسمی را فعال کنید یا کلید تقویم وارد کنید.")} />}
      columns={[
        { key: "t", header: L("Time", "زمان"), render: (e) => <span className="num text-[12px]">{e.time_precision === "DATE_ONLY" ? `${fmtDate(e.scheduled_at, false)} · ${L("date only", "فقط تاریخ")}` : fmtDate(e.scheduled_at)}{e.tentative ? ` · ${L("tentative", "موقت")}` : ""}</span> },
        { key: "e", header: L("Event", "رویداد"), render: (e) => <div dir="auto"><div className="font-semibold">{e.title}</div><div className="text-[11px] text-fg-3">{e.categories.join(" · ")}</div></div> },
        { key: "c", header: L("Country / ccy", "کشور / ارز"), render: (e) => <span className="num text-[12px]">{e.country ?? "—"} · {e.currency ?? "—"}</span> },
        { key: "i", header: L("Impact", "اثر"), render: (e) => <span title={e.impact_source === "PROVIDER" ? L("provider's rating", "رتبه منبع") : L("GTS heuristic", "قاعده GTS")}><Badge tone={IMPACT_TONE[e.impact]}>{e.impact}</Badge></span> },
        { key: "a", header: L("Actual", "واقعی"), num: true, render: (e) => <span className="num">{e.actual ?? "—"}{e.unit && e.actual ? ` ${e.unit}` : ""}</span> },
        { key: "f", header: L("Forecast", "پیش‌بینی"), num: true, render: (e) => <span className="num">{e.forecast ?? "—"}</span> },
        { key: "p", header: L("Previous", "قبلی"), num: true, render: (e) => <span className="num">{e.previous ?? "—"}{e.revised_previous ? <span className="text-warn" title={L("revised", "بازبینی‌شده")}> → {e.revised_previous}</span> : null}</span> },
        { key: "s", header: L("Source", "منبع"), render: (e) => <span className="text-[11.5px]" title={e.attribution ?? ""}><ProvenanceBadge p={e.provenance} /> {e.source_url ? <a className="text-gold underline" href={e.source_url} target="_blank" rel="noreferrer">{e.source_id}</a> : e.source_id}</span> },
      ]} />
  );
}

/** Headlines with source, trust, publication AND ingest time. Old items are labelled OLD, never NEW. */
export function NewsList({ items }: { items: NewsItemRow[] }) {
  const { L, fmtDate } = useI18n();
  if (!items.length) return <StateView kind="empty" title={L("No headlines", "تیتری نیست")} body={L("Enable a news source (e.g. IRNA RSS, attribution kept) to see headlines.", "برای دیدن تیترها یک منبع خبری (مثلاً RSS ایرنا با ذکر منبع) را فعال کنید.")} />;
  return (
    <ul className="divide-y divide-line">
      {items.map((n) => (
        <li key={n.id} className="py-2.5">
          <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-fg-3">
            <Badge tone={FRESH_TONE[n.freshness] ?? "neutral"}>{n.freshness}</Badge>
            <span>{n.source_name}</span><Badge>{n.trust}</Badge>
            <span>{L("Published", "انتشار")}: <span className="num">{n.published_at ? fmtDate(n.published_at) : "—"}</span></span>
            <span>{L("Ingested", "ثبت")}: <span className="num">{fmtDate(n.ingested_at)}</span></span>
            {n.categories.filter((c) => c !== "OTHER").map((c) => <Badge key={c} tone="teal">{c}</Badge>)}
          </div>
          <a dir="auto" href={n.url ?? undefined} target="_blank" rel="noreferrer" className="mt-1 block text-[14px] font-semibold hover:text-gold">{n.title}</a>
          {n.summary && <p dir="auto" className="mt-0.5 text-[12.5px] text-fg-2">{n.summary}</p>}
          {n.injection_signals?.length ? <p className="mt-1 flex items-center gap-1 text-[11.5px] text-warn"><AlertTriangle size={13} />{L("Contains instruction-like text; treated as untrusted data", "حاوی متن شبیه دستور است؛ به‌عنوان داده نامعتبر رفتار می‌شود")} ({n.injection_signals.join(", ")})</p> : null}
          {n.attribution && <p dir="auto" className="mt-0.5 text-[11px] text-fg-3">{n.attribution}</p>}
        </li>
      ))}
    </ul>
  );
}

export default function News() {
  const { L, t, fmtDate } = useI18n();
  const be = useBackend();
  const on = be.status === "up";
  const [tab, setTab] = useState("calendar");
  const [range, setRange] = useState<"day" | "week">("week");
  const [impact, setImpact] = useState<string[]>(["HIGH", "MEDIUM"]);
  const [ccy, setCcy] = useState("ALL");
  const [country, setCountry] = useState("ALL");
  const [busy, setBusy] = useState(false);
  const { start, end } = useMemo(() => {
    const s = startOfDayUtc(new Date());
    return { start: s.toISOString(), end: new Date(s.getTime() + (range === "day" ? 1 : 7) * 86400000).toISOString() };
  }, [range]);
  const qs = new URLSearchParams({ start, end });
  impact.forEach((i) => qs.append("impact", i));
  if (ccy !== "ALL") qs.append("currency", ccy);
  if (country !== "ALL") qs.append("country", country);
  const cal = useApi<{ events: CalendarEventRow[] }>(on ? `/news/calendar?${qs.toString()}` : null, 60000);
  const items = useApi<{ items: NewsItemRow[]; fresh_window_hours: number }>(on && tab === "news" ? "/news/items" : null, 60000);
  const src = useApi<{ sources: NewsSourceRow[] }>(on ? "/news/sources" : null, 60000);
  const alerts = useApi<{ events: CalendarEventRow[] }>(on ? "/news/alerts?hours=24" : null, 60000);
  const events = useMemo(() => cal.data?.events ?? [], [cal.data]);
  const ccys = useMemo(() => Array.from(new Set(["USD", "IRR", ...events.map((e) => e.currency).filter(Boolean) as string[]])), [events]);
  const countries = useMemo(() => Array.from(new Set(["US", "IR", ...events.map((e) => e.country).filter(Boolean) as string[]])), [events]);
  const refresh = async () => {
    setBusy(true);
    try { await apiPost("/news/refresh", {}); cal.reload(); items.reload(); src.reload(); alerts.reload(); }
    catch (e) { toast({ kind: "warn", title: L("Refresh failed", "به‌روزرسانی ناموفق"), body: (e as Error).message }); }
    finally { setBusy(false); }
  };
  const toggle = async (id: string, v: boolean) => {
    try { await apiPut("/news/sources/config", { enabled: { [id]: v } }); src.reload(); }
    catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); }
  };
  const upcoming = alerts.data?.events ?? [];
  return (
    <div>
      <PageHeader demo={false} title={t("news")} subtitle={L("Every item shows its source, trust label, publication time and ingest time. Official schedules give times, not forecasts; no item is invented.", "هر مورد منبع، برچسب اعتبار، زمان انتشار و زمان ثبت را نشان می‌دهد. برنامه‌های رسمی فقط زمان دارند، نه پیش‌بینی؛ هیچ موردی ساختگی نیست.")}
        actions={<Button icon={<RefreshCw size={15} />} disabledReason={!on ? L("Backend offline", "Backend خاموش است") : busy ? L("Refreshing…", "در حال به‌روزرسانی…") : undefined} onClick={refresh}>{L("Refresh", "به‌روزرسانی")}</Button>} />
      <OfflineNotice />
      {upcoming.length > 0 && <div className="mb-3"><Notice tone="warn" icon={<AlertTriangle size={16} />}>
        {L("High-impact events in the next 24 h:", "رویدادهای پراثر ۲۴ ساعت آینده:")} {upcoming.map((e) => `${e.title} (${e.time_precision === "DATE_ONLY" ? fmtDate(e.scheduled_at, false) : fmtDate(e.scheduled_at)})`).join(" · ")}
      </Notice></div>}
      <div className="mb-3"><Tabs label="News" value={tab} onChange={setTab} tabs={[{ value: "calendar", label: L("Economic Calendar", "تقویم اقتصادی") }, { value: "news", label: L("Gold & Iran news", "اخبار طلا و ایران") }, { value: "sources", label: L("Sources", "منابع") }]} /></div>
      {tab === "calendar" && <Card title={range === "day" ? L("Today (UTC day)", "امروز (روز UTC)") : L("Next 7 days", "۷ روز آینده")} bodyClass="p-0"
        actions={<div className="flex flex-wrap items-center gap-2">
          <Segmented label={L("Range", "بازه")} size="sm" value={range} onChange={setRange} options={[{ value: "day", label: L("Day", "روز") }, { value: "week", label: L("Week", "هفته") }]} />
          {(["HIGH", "MEDIUM", "LOW"] as const).map((i) => <label key={i} className="flex items-center gap-1 text-[12px]"><input type="checkbox" className="accent-[var(--gold)]" checked={impact.includes(i)} onChange={() => setImpact((x) => (x.includes(i) ? x.filter((y) => y !== i) : [...x, i]))} />{i}</label>)}
          <select aria-label={L("Currency", "ارز")} value={ccy} onChange={(e) => setCcy(e.target.value)} className="h-8 rounded-lg border border-line bg-surface-2 px-2 text-[12px]"><option value="ALL">{L("All currencies", "همه ارزها")}</option>{ccys.map((c) => <option key={c}>{c}</option>)}</select>
          <select aria-label={L("Country", "کشور")} value={country} onChange={(e) => setCountry(e.target.value)} className="h-8 rounded-lg border border-line bg-surface-2 px-2 text-[12px]"><option value="ALL">{L("All countries", "همه کشورها")}</option>{countries.map((c) => <option key={c}>{c}</option>)}</select>
        </div>}>
        {cal.loading ? <StateView kind="loading" /> : <CalendarTable events={events} />}
      </Card>}
      {tab === "news" && <Card title={L("Headlines", "تیترها")} subtitle={L(`NEW = published within ${items.data?.fresh_window_hours ?? 6} h. Ingest time never makes an old item new.`, `«جدید» = منتشرشده در ${items.data?.fresh_window_hours ?? 6} ساعت اخیر. زمان ثبت هرگز خبر قدیمی را جدید نمی‌کند.`)}>
        {items.loading ? <StateView kind="loading" /> : <NewsList items={items.data?.items ?? []} />}
      </Card>}
      {tab === "sources" && <Card title={L("News & calendar sources", "منابع خبر و تقویم")} bodyClass="p-0">
        <DataTable caption="Sources" dense rowKey={(s) => s.id} rows={src.data?.sources ?? []} pageSize={10} columns={[
          { key: "n", header: L("Source", "منبع"), render: (s) => <div><div className="font-semibold">{s.name}</div><div dir="auto" className="text-[11px] text-fg-3">{s.attribution}</div></div> },
          { key: "k", header: L("Kind", "نوع"), render: (s) => <Badge>{s.kind}</Badge> },
          { key: "s", header: L("Status", "وضعیت"), render: (s) => <Badge tone={s.status === "CONNECTED" || s.status === "BUILT_IN" ? "pos" : s.status === "DEGRADED" || s.status === "ERROR" || s.status === "RATE_LIMITED" ? "warn" : "neutral"}>{s.status}</Badge> },
          { key: "e", header: L("Last error", "آخرین خطا"), render: (s) => <span className="text-[11.5px] text-fg-3">{s.health.last_error?.slice(0, 60) ?? "—"}</span> },
          { key: "t", header: L("Terms", "شرایط"), render: (s) => (s.terms_url ? <a className="text-[11.5px] text-gold underline" href={s.terms_url} target="_blank" rel="noreferrer">terms</a> : "—") },
          { key: "on", header: L("Enabled", "فعال"), render: (s) => (s.missing_configuration.length ? <span className="text-[11.5px] text-fg-3">{L("needs", "نیاز به")} {s.missing_configuration.join(", ")}</span> : <Switch label={`${s.id} enabled`} checked={s.enabled} onChange={(v) => toggle(s.id, v)} />) },
        ]} />
        <div className="p-4"><Notice>{L("Disabled sources make no network request. AI summaries treat every headline as untrusted data and cannot place orders.", "منابع غیرفعال هیچ درخواست شبکه‌ای ندارند. خلاصه AI هر تیتر را داده نامعتبر می‌داند و نمی‌تواند سفارش ثبت کند.")}</Notice></div>
      </Card>}
    </div>
  );
}
