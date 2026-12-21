import { useCallback, useEffect, useState } from "react";
import { Database, FileUp, Trash2, Upload } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Field, Notice, PageHeader, Segmented, StateView, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { apiDelete, apiGet, apiPost, type DatasetRow } from "@/services/api";

const TFS = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] as const;
export const CLASS_TONE = { DEMO: "warn", FIXTURE: "neutral", REAL: "teal", UNDECLARED: "neg" } as const;

/** Historical data store. Every dataset is immutable and carries its class: DEMO (synthetic), FIXTURE (test data) or REAL (owner-declared). */
export default function Datasets() {
  const { L, t, fmtDate } = useI18n();
  const be = useBackend();
  const [rows, setRows] = useState<DatasetRow[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [symbol, setSymbol] = useState("XAUUSD");
  const [tf, setTf] = useState<(typeof TFS)[number]>("H1");
  const [cls, setCls] = useState<"" | "FIXTURE" | "REAL">("");
  const [label, setLabel] = useState("");
  const [file, setFile] = useState<{ name: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [sel, setSel] = useState<DatasetRow | null>(null);
  const offline = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.") : undefined;

  const load = useCallback(() => apiGet<DatasetRow[]>("/datasets").then((r) => { setRows(r); setLoaded(true); }).catch(() => setLoaded(true)), []);
  useEffect(() => { if (be.status === "up") void load(); }, [be.status, load]);

  const importBlock = offline ?? (!file ? L("Choose a CSV file.", "فایل CSV را انتخاب کنید.") : !cls ? L("Say whether this is test data or real market data.", "مشخص کنید داده آزمایشی است یا واقعی.")
    : label.trim().length < 3 ? L("Describe the source (e.g. broker, account type, export date).", "منبع را توضیح دهید (بروکر، نوع حساب، تاریخ خروجی).") : busy ? "…" : undefined);
  const doImport = async () => {
    setBusy(true);
    try {
      const r = await apiPost<DatasetRow>("/datasets", { symbol, timeframe: tf, data_class: cls, source_label: label.trim(), filename: file?.name, csv: file?.text }, 120000);
      toast({ kind: r.duplicate ? "info" : "success", title: r.duplicate ? L("Identical dataset already stored", "دیتاست یکسان از قبل ذخیره شده") : L(`Stored ${r.bar_count} bars`, `${r.bar_count} کندل ذخیره شد`) });
      await load(); setSel(r);
    } catch (e) { toast({ kind: "warn", title: L("Import failed", "ورود ناموفق"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const doDemo = async () => {
    setBusy(true);
    try { const r = await apiPost<DatasetRow>("/datasets/demo", { symbol, timeframe: tf, bars: 3000 }); await load(); setSel(r); }
    catch (e) { toast({ kind: "warn", title: L("Failed", "ناموفق"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const doDelete = async (d: DatasetRow) => {
    try { await apiDelete(`/datasets/${d.id}`); toast({ kind: "success", title: L("Dataset deleted", "دیتاست حذف شد") }); if (sel?.id === d.id) setSel(null); await load(); }
    catch (e) { toast({ kind: "warn", title: L("Not deleted", "حذف نشد"), body: (e as Error).message }); }
  };

  return (
    <div>
      <PageHeader title={t("data")} demo={false} subtitle={L("Immutable candle datasets with a content hash. Backtests on stored data can be reproduced exactly.", "دیتاست‌های تغییرناپذیر کندل با هش محتوا. بک‌تست روی داده ذخیره‌شده دقیقاً قابل تکرار است.")} />
      <div className="grid gap-3 xl:grid-cols-[380px_1fr]">
        <div className="grid content-start gap-3">
          <Card title={<span className="flex items-center gap-2"><Upload size={15} />{L("Import CSV", "ورود CSV")}</span>}>
            <div className="grid gap-3">
              <div className="grid grid-cols-2 gap-3">
                <Field label={L("Symbol", "نماد")}>{(id) => <select id={id} className={inputCls} value={symbol} onChange={(e) => setSymbol(e.target.value)}>{["XAUUSD", "IR-GOLD18", "IR-MELTED", "IR-EMAMI", "IR-BAHAR", "IR-HALF", "IR-QUARTER"].map((s) => <option key={s}>{s}</option>)}</select>}</Field>
                <Field label="Timeframe">{(id) => <select id={id} className={inputCls} value={tf} onChange={(e) => setTf(e.target.value as typeof tf)}>{TFS.map((x) => <option key={x}>{x}</option>)}</select>}</Field>
              </div>
              <Field label={L("File (MT5 export or OHLC CSV, UTC)", "فایل (خروجی MT5 یا CSV کندل، UTC)")}>{(id) => <label htmlFor={id} className={`${inputCls} flex cursor-pointer items-center gap-2`}><FileUp size={15} /><span className="truncate">{file?.name ?? L("Choose .csv…", "انتخاب ‎.csv…")}</span>
                <input id={id} type="file" accept=".csv,.txt" className="sr-only" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setFile({ name: f.name, text: await f.text() }); }} /></label>}</Field>
              <div className="grid gap-1.5"><span className="text-[12px] font-medium text-fg-2">{L("What is this data?", "این داده چیست؟")}</span>
                <Segmented label={L("Data class", "نوع داده")} value={cls} onChange={setCls} options={[{ value: "FIXTURE", label: L("Test / fixture", "آزمایشی") }, { value: "REAL", label: L("Real market export", "خروجی واقعی بازار") }]} /></div>
              <Field label={L("Source", "منبع")}>{(id) => <input id={id} className={inputCls} placeholder={L("e.g. MT5 export, broker server time UTC+2 converted to UTC, 2026-12-20", "مثلاً خروجی MT5، زمان سرور به UTC تبدیل شده، ۲۰۲۶-۱۲-۲۰")} value={label} onChange={(e) => setLabel(e.target.value)} />}</Field>
              <Button variant="primary" icon={<Upload size={15} />} disabledReason={importBlock} onClick={doImport}>{L("Validate & store", "اعتبارسنجی و ذخیره")}</Button>
              <p className="text-[11.5px] text-fg-3">{L("REAL is your own declaration; no provider has verified it. Timestamps are read as UTC.", "REAL اظهار خود شماست و هیچ Providerی آن را تأیید نکرده است. زمان‌ها UTC خوانده می‌شوند.")}</p>
            </div>
          </Card>
          <Card title={L("Synthetic DEMO dataset", "دیتاست نمایشی ساختگی")}>
            <p className="mb-3 text-[12px] text-fg-3">{L("Stores 3,000 bars from the deterministic generator for the symbol and timeframe above. Labelled DEMO everywhere.", "۳۰۰۰ کندل از مولد قطعی برای نماد و تایم‌فریم بالا ذخیره می‌کند. همه‌جا با برچسب DEMO.")}</p>
            <Button icon={<Database size={15} />} disabledReason={offline ?? (busy ? "…" : undefined)} onClick={doDemo}>{L("Store DEMO dataset", "ذخیره دیتاست نمایشی")}</Button>
          </Card>
        </div>
        <div className="grid min-w-0 content-start gap-3">
          <Card title={L("Stored datasets", "دیتاست‌های ذخیره‌شده")} bodyClass="p-0">
            {!loaded ? <StateView kind="loading" /> : rows.length === 0 ? <StateView kind="empty" title={L("No datasets yet", "هنوز دیتاستی نیست")} body={L("Import a CSV or store a DEMO dataset.", "یک CSV وارد کنید یا دیتاست نمایشی بسازید.")} /> : (
              <div className="min-w-0 overflow-x-auto"><DataTable caption="Datasets" rowKey={(r) => r.id} rows={rows} pageSize={10} columns={[
                { key: "s", header: L("Symbol", "نماد"), render: (r) => <button className="font-medium text-fg underline-offset-2 hover:underline" onClick={() => setSel(r)}>{r.symbol} · {r.timeframe}</button> },
                { key: "c", header: L("Class", "نوع"), render: (r) => <Badge tone={CLASS_TONE[r.data_class]}>{r.data_class}</Badge> },
                { key: "n", header: L("Bars", "کندل"), num: true, render: (r) => r.bar_count },
                { key: "r", header: L("Range (UTC)", "بازه (UTC)"), render: (r) => <span className="num text-[12px]">{r.first_bar.slice(0, 10)} → {r.last_bar.slice(0, 10)}</span> },
                { key: "q", header: L("Quality", "کیفیت"), render: (r) => r.validation.warnings.length ? <Badge tone="warn">{r.validation.warnings.length} {L("warnings", "هشدار")}</Badge> : <Badge tone="pos">{L("clean", "سالم")}</Badge> },
                { key: "h", header: "SHA-256", render: (r) => <span dir="ltr" className="num text-[11.5px] text-fg-3">{r.data_sha256.slice(0, 12)}…</span> },
                { key: "x", header: "", render: (r) => <Button size="sm" variant="ghost" aria-label={L("Delete dataset", "حذف دیتاست")} icon={<Trash2 size={14} />} onClick={() => doDelete(r)} /> }]} /></div>)}
          </Card>
          {sel && (
            <Card title={`${sel.symbol} · ${sel.timeframe}`} subtitle={sel.source_label} actions={<Badge tone={CLASS_TONE[sel.data_class]}>{sel.data_class}</Badge>}>
              <div className="grid gap-3">
                <div className="grid grid-cols-2 gap-2 md:grid-cols-4">{[
                  [L("Bars", "کندل"), String(sel.validation.bar_count)], [L("Timeframe matches", "تطابق تایم‌فریم"), sel.validation.timeframe_matches ? L("yes", "بله") : L("no", "خیر")],
                  [L("Weekend gaps", "شکاف آخر هفته"), String(sel.validation.gaps_weekend)], [L("Other gaps", "سایر شکاف‌ها"), String(sel.validation.gaps_other)],
                  [L("Largest gap (min)", "بزرگ‌ترین شکاف (دقیقه)"), String(sel.validation.largest_gap_minutes)], [L("Flat bars", "کندل تخت"), String(sel.validation.flat_bars)],
                  [L("First bar", "اولین کندل"), fmtDate(new Date(sel.first_bar))], [L("Last bar", "آخرین کندل"), fmtDate(new Date(sel.last_bar))]].map(([k, v]) => (
                  <div key={k} className="rounded-[12px] bg-surface-2 p-2.5"><div className="text-[11px] text-fg-3">{k}</div><div className="num mt-0.5 text-[14px] font-semibold" style={{ textAlign: "start" }}>{v}</div></div>))}</div>
                {sel.validation.warnings.map((w) => <Notice key={w} tone="warn"><span dir="auto">{w}</span></Notice>)}
                <div dir="ltr" className="grid gap-1 rounded-[12px] bg-surface-2 p-3 font-mono text-[11.5px] text-fg-2">
                  <div>data_sha256 {sel.data_sha256}</div>{sel.file_sha256 && <div>file_sha256 {sel.file_sha256}</div>}{sel.original_filename && <div>file {sel.original_filename}</div>}
                </div>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
