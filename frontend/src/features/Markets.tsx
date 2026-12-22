import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { GitCompare, PencilLine, Star } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Delta, Field, Modal, Notice, PageHeader, StateView, Tabs, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { useBackend } from "@/hooks/useBackend";
import { apiPut, type QuoteRow } from "@/services/api";
import { OfflineNotice, ProvenanceBadge, QualityBadge, StalenessBadge } from "./common";
import { IranUnitsCard, ProviderStatusCard } from "./MarketProviders";

interface Inst { symbol: string; name: string; name_fa: string; market: string; category: string; quote_currency: string }
const GROUP = (i: Inst) => (i.market === "GLOBAL" ? "global" : i.category === "COIN" ? "coins" : "iran");
const num = (v: string | null | undefined) => (v == null || v === "" ? null : Number(v));

export default function Markets() {
  const { L, t, fmtNum, lang } = useI18n();
  const nav = useNavigate();
  const be = useBackend();
  const on = be.status === "up";
  const inst = useApi<Inst[]>(on ? "/market/instruments" : null);
  const quotes = useApi<QuoteRow[]>(on ? "/market/quotes" : null, 5000);
  const [tab, setTab] = useState("global");
  const [q, setQ] = useState("");
  const [watch, setWatch] = useState<string[]>(() => JSON.parse(localStorage.getItem("gts.watch") ?? '["XAUUSD","IR-EMAMI"]'));
  const [cmp, setCmp] = useState<string[]>([]);
  const [edit, setEdit] = useState<string | null>(null);
  const [mq, setMq] = useState({ bid: "", ask: "", source: "" });
  const toggleWatch = (s: string) => { const nx = watch.includes(s) ? watch.filter((x) => x !== s) : [...watch, s]; setWatch(nx); localStorage.setItem("gts.watch", JSON.stringify(nx)); };
  const rows = useMemo(() => (inst.data ?? [])
    .filter((i) => (tab === "watch" ? watch.includes(i.symbol) : GROUP(i) === tab))
    .filter((i) => `${i.symbol} ${i.name} ${i.name_fa}`.toLowerCase().includes(q.toLowerCase()))
    .map((i) => ({ i, q: quotes.data?.find((x) => x.symbol === i.symbol) })), [inst.data, quotes.data, tab, q, watch]);
  const digits = (s: string) => (s === "XAUUSD" || s === "XAGUSD" || s === "DXY" ? (s === "XAGUSD" ? 3 : 2) : 0);
  const fq = (v: string | null | undefined, sym: string) => { const x = num(v); return x == null ? "—" : fmtNum(x, digits(sym)); };
  const saveManual = async () => {
    if (!edit) return;
    try { await apiPut(`/market/quotes/${edit}`, mq); toast({ kind: "success", title: L("Manual quote saved", "قیمت دستی ذخیره شد"), body: L("Shown as MANUAL with your source and time.", "به‌صورت MANUAL با منبع و زمان شما نمایش داده می‌شود.") }); setEdit(null); quotes.reload(); }
    catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); }
  };
  const demoCount = (quotes.data ?? []).filter((x) => x.data_quality === "DEMO").length;
  const realCount = (quotes.data ?? []).filter((x) => x.provenance === "REAL" && x.staleness?.state === "FRESH").length;
  return (
    <div>
      <PageHeader demo={demoCount > 0} title={t("markets")} subtitle={realCount ? L(`${realCount} instrument(s) have a fresh provider quote. Every row shows its provenance, age and quality score.`, `${realCount} دارایی قیمت تازه از منبع دارند. هر ردیف منشأ، سن و امتیاز کیفیت را نشان می‌دهد.`) : L("No fresh provider quote. Rows are DEMO (synthetic) unless you enter a MANUAL quote with its source; provenance, age and quality are shown per row.", "قیمت تازه‌ای از منبع وجود ندارد. ردیف‌ها نمایشی (ساختگی) هستند مگر قیمت دستی با منبع وارد کنید؛ منشأ، سن و کیفیت هر ردیف نمایش داده می‌شود.")}
        actions={<Button icon={<GitCompare size={15} />} disabled={cmp.length < 2} disabledReason={cmp.length < 2 ? L("Select at least two instruments", "حداقل دو دارایی انتخاب کنید") : undefined} onClick={() => nav(`/chart?symbol=${cmp[0]}&compare=${cmp.slice(1).join(",")}`)}>{L("Compare", "مقایسه")} ({cmp.length})</Button>} />
      <OfflineNotice />
      <Card bodyClass="p-0">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 pt-2">
          <Tabs label={L("Market groups", "گروه بازار")} value={tab} onChange={setTab} tabs={[
            { value: "global", label: L("Global Gold", "طلای جهانی") }, { value: "iran", label: L("Iranian Gold", "طلای ایران") },
            { value: "coins", label: L("Coins", "سکه") }, { value: "watch", label: L("Watchlist", "دیده‌بان"), badge: <Badge>{watch.length}</Badge> }]} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={L("Filter…", "فیلتر…")} aria-label={L("Filter instruments", "فیلتر دارایی‌ها")} className={`${inputCls} mb-2 w-[220px]`} />
        </div>
        {rows.length ? <DataTable caption="Instruments" rowKey={(r) => r.i.symbol} rows={rows} pageSize={10} columns={[
          { key: "cmp", header: "", width: "36px", render: (r) => <input type="checkbox" aria-label={`Compare ${r.i.symbol}`} checked={cmp.includes(r.i.symbol)} onChange={() => setCmp((c) => c.includes(r.i.symbol) ? c.filter((x) => x !== r.i.symbol) : [...c, r.i.symbol])} className="accent-[var(--gold)]" /> },
          { key: "n", header: L("Instrument", "دارایی"), sort: (r) => r.i.name, render: (r) => <button className="text-start" onClick={() => nav(`/chart?symbol=${r.i.symbol}`)}><div className="font-semibold">{lang === "fa" ? r.i.name_fa : r.i.name}</div></button> },
          { key: "s", header: L("Symbol", "نماد"), sort: (r) => r.i.symbol, render: (r) => <span className="num text-fg-2">{r.i.symbol}</span> },
          { key: "l", header: L("Last", "آخرین"), num: true, sort: (r) => num(r.q?.last_price) ?? 0, render: (r) => fq(r.q?.last_price, r.i.symbol) },
          { key: "b", header: "Bid", num: true, render: (r) => fq(r.q?.bid, r.i.symbol) },
          { key: "a", header: "Ask", num: true, render: (r) => fq(r.q?.ask, r.i.symbol) },
          { key: "sp", header: L("Spread", "اسپرد"), num: true, render: (r) => (r.q?.ask != null && r.q?.bid != null ? fmtNum(Number(r.q.ask) - Number(r.q.bid), digits(r.i.symbol)) : "—") },
          { key: "cp", header: L("Change %", "تغییر ٪"), num: true, render: (r) => (r.q?.change_pct != null ? <Delta v={Number(r.q.change_pct)} pct /> : "—") },
          { key: "p", header: L("Provider", "منبع"), render: (r) => <span className="text-fg-3">{r.q?.source ?? r.q?.provider_id ?? "—"}</span> },
          { key: "ts", header: L("Timestamp (UTC)", "زمان (UTC)"), render: (r) => <span className="num text-fg-3">{r.q ? (r.q.source_timestamp ?? r.q.event_timestamp).slice(0, 19).replace("T", " ") : "—"}</span> },
          { key: "dq", header: L("Provenance", "منشأ"), render: (r) => <ProvenanceBadge p={r.q?.provenance ?? r.q?.data_quality} /> },
          { key: "st", header: L("Age", "سن داده"), render: (r) => <StalenessBadge q={r.q} /> },
          { key: "qs", header: L("Quality", "کیفیت"), render: (r) => <QualityBadge q={r.q} /> },
          { key: "act", header: "", render: (r) => <div className="flex gap-1">
            <Button size="sm" variant="ghost" aria-label={`Watchlist ${r.i.symbol}`} onClick={() => toggleWatch(r.i.symbol)}><Star size={15} className={watch.includes(r.i.symbol) ? "fill-[var(--gold)] text-gold" : ""} /></Button>
            <Button size="sm" variant="ghost" aria-label={`Manual quote ${r.i.symbol}`} onClick={() => { setEdit(r.i.symbol); setMq({ bid: "", ask: "", source: "" }); }}><PencilLine size={15} /></Button></div> },
        ]} /> : <StateView kind={on ? "empty" : "disconnected"} />}
      </Card>
      <div className="mt-3"><ProviderStatusCard online={on} /></div>
      {tab === "iran" && <div className="mt-3"><IranUnitsCard online={on} /></div>}
      <div className="mt-3"><Notice>{L("Price alerts arrive as Notifications/Telegram once a live data source is configured; with DEMO quotes they would be meaningless, so they are not offered.", "هشدار قیمت پس از پیکربندی منبع داده زنده از طریق اعلان/تلگرام ارائه می‌شود؛ با قیمت نمایشی بی‌معنا است و ارائه نمی‌شود.")}</Notice></div>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={`${L("Manual quote", "قیمت دستی")} — ${edit}`}
        footer={<><Button variant="ghost" onClick={() => setEdit(null)}>{t("cancel")}</Button><Button variant="primary" disabledReason={!mq.bid || !mq.ask || mq.source.length < 2 ? L("Bid, ask and source are required", "خرید، فروش و منبع لازم است") : undefined} onClick={saveManual}>{t("confirm")}</Button></>}>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Bid">{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" value={mq.bid} onChange={(e) => setMq({ ...mq, bid: e.target.value })} />}</Field>
          <Field label="Ask">{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} inputMode="decimal" value={mq.ask} onChange={(e) => setMq({ ...mq, ask: e.target.value })} />}</Field>
          <Field label={L("Source", "منبع")}>{(id) => <input id={id} className={inputCls} placeholder={L("e.g. dealer quote, site name", "مثلاً قیمت صراف، نام سایت")} value={mq.source} onChange={(e) => setMq({ ...mq, source: e.target.value })} />}</Field>
        </div>
        <p className="mt-2 text-[11.5px] text-fg-3">{L("Manual quotes are used for paper fills and show as MANUAL with your source and the time you entered them.", "قیمت دستی برای اجرای کاغذی استفاده می‌شود و با منبع و زمان ورود شما به‌صورت MANUAL نمایش داده می‌شود.")}</p>
      </Modal>
    </div>
  );
}
