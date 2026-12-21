import { useCallback, useEffect, useState } from "react";
import { Calculator, FileCheck2, Save } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, Field, Notice, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { SPEC_FIELDS, apiGet, apiPost, apiPut, type ContractSpecRow, type PositionSizeResult, type SpecField } from "@/services/api";

/** Owner-entered contract specification per symbol. No broker is assumed; nothing is pre-filled with "typical" values. */
const LABELS: Record<SpecField, [string, string, string]> = {
  contract_size: ["Contract size (units / lot)", "اندازه قرارداد (واحد/لات)", "MT5: Contract size"],
  tick_size: ["Tick size", "اندازه تیک", "MT5: Tick size"],
  tick_value: ["Tick value (per 1 lot, account currency)", "ارزش تیک (هر لات، ارز حساب)", "MT5: Tick value"],
  min_volume: ["Minimum volume", "حداقل حجم", "MT5: Minimal volume"],
  volume_step: ["Volume step", "گام حجم", "MT5: Volume step"],
  max_volume: ["Maximum volume", "حداکثر حجم", "MT5: Maximal volume"],
  leverage: ["Leverage (1:x)", "اهرم (۱:x)", "Account leverage"],
  margin_rate: ["Margin rate (0–1, optional)", "نرخ مارجین (۰ تا ۱، اختیاری)", "Overrides leverage"],
  spread: ["Typical spread (price units)", "اسپرد معمول (واحد قیمت)", "Average spread"],
  commission_per_lot_side: ["Commission per lot per side", "کمیسیون هر لات هر طرف", "Broker fee schedule"],
};
const STATUS_TONE = { OK: "pos", BELOW_MIN_VOLUME: "warn", INSUFFICIENT_MARGIN: "neg", INCOMPLETE_SPEC: "warn", INVALID_INPUT: "neg" } as const;

export default function ContractSection() {
  const { L } = useI18n();
  const be = useBackend();
  const [rows, setRows] = useState<ContractSpecRow[]>([]);
  const [symbol, setSymbol] = useState("XAUUSD");
  const [form, setForm] = useState<Record<string, string>>({});
  const [source, setSource] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [calc, setCalc] = useState({ equity: "", entry: "", stop: "", risk_pct: "" });
  const [size, setSize] = useState<PositionSizeResult | null>(null);
  const offline = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.") : undefined;
  const cur = rows.find((r) => r.symbol === symbol);

  const load = useCallback(() => apiGet<ContractSpecRow[]>("/instruments/specs").then(setRows).catch(() => setRows([])), []);
  useEffect(() => { if (be.status === "up") void load(); }, [be.status, load]);
  useEffect(() => {
    if (!cur) return;
    setForm(Object.fromEntries([...SPEC_FIELDS, "account_currency"].map((f) => [f, (cur as unknown as Record<string, string | null>)[f] ?? ""])));
    setSource(cur.source ?? ""); setConfirm(false); setSize(null);
  }, [cur]);

  const save = async () => {
    setBusy(true);
    try {
      const body: Record<string, unknown> = Object.fromEntries([...SPEC_FIELDS, "account_currency"].map((f) => [f, form[f]?.trim() ? form[f].trim() : null]));
      await apiPut(`/instruments/${symbol}/spec`, { ...body, source: source.trim() || null, confirm_verified: confirm });
      await load();
      toast({ kind: "success", title: confirm ? L("Saved as VERIFIED", "به‌عنوان تأییدشده ذخیره شد") : L("Saved as UNVERIFIED", "به‌عنوان تأییدنشده ذخیره شد") });
    } catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const compute = async () => {
    setBusy(true);
    try { setSize(await apiPost<PositionSizeResult>(`/instruments/${symbol}/position-size`, calc)); }
    catch (e) { toast({ kind: "warn", title: L("Could not compute", "محاسبه نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const calcBlock = offline ?? (Object.values(calc).some((v) => !v.trim()) ? L("Fill equity, entry, stop and risk %.", "سرمایه، ورود، حد ضرر و ٪ ریسک را پر کنید.") : busy ? "…" : undefined);

  return (
    <div className="mt-3 grid gap-3 xl:grid-cols-[1.4fr_1fr]">
      <Card title={<span className="flex items-center gap-2"><FileCheck2 size={15} />{L("Contract specification", "مشخصات قرارداد")}</span>}
        subtitle={L("Broker-specific. Copy each value from your broker's own symbol specification.", "وابسته به بروکر. هر مقدار را از مشخصات نماد بروکر خودتان وارد کنید.")}
        actions={cur && <Badge tone={cur.verification === "VERIFIED" ? "pos" : "warn"}>{cur.verification}</Badge>}>
        <div className="grid gap-3">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            <Field label={L("Symbol", "نماد")}>{(id) => <select id={id} className={inputCls} value={symbol} onChange={(e) => setSymbol(e.target.value)}>{(rows.length ? rows.map((r) => r.symbol) : ["XAUUSD"]).map((s) => <option key={s}>{s}</option>)}</select>}</Field>
            <Field label={L("Account currency", "ارز حساب")}>{(id) => <input id={id} className={inputCls} value={form.account_currency ?? ""} onChange={(e) => setForm({ ...form, account_currency: e.target.value.toUpperCase() })} />}</Field>
            {SPEC_FIELDS.map((f) => (
              <Field key={f} label={L(LABELS[f][0], LABELS[f][1])} hint={LABELS[f][2]}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} placeholder={L("not set", "تعیین نشده")} value={form[f] ?? ""} onChange={(e) => setForm({ ...form, [f]: e.target.value })} />}</Field>
            ))}
          </div>
          {cur && cur.missing_for_sizing.length > 0 && <Notice tone="warn">{L("Missing for position sizing: ", "برای محاسبه حجم کم است: ")}<span dir="ltr">{cur.missing_for_sizing.join(", ")}</span></Notice>}
          <Field label={L("Where you checked these values", "منبع بررسی این مقادیر")}>{(id) => <input id={id} className={inputCls} placeholder={L("e.g. MT5 → Symbol → Specification, account type, date", "مثلاً MT5 ← Symbol ← Specification، نوع حساب، تاریخ")} value={source} onChange={(e) => setSource(e.target.value)} />}</Field>
          <label className="flex items-start gap-2 text-[12.5px] text-fg-2"><input type="checkbox" className="mt-1" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            {L("I confirm these values match my broker's specification (marks VERIFIED; requires every sizing and margin field and a source).", "تأیید می‌کنم این مقادیر با مشخصات بروکر من یکسان است (وضعیت تأییدشده؛ همه فیلدهای حجم و مارجین و منبع لازم است).")}</label>
          <div><Button variant="primary" icon={<Save size={15} />} disabledReason={offline ?? (busy ? "…" : undefined)} onClick={save}>{L("Save specification", "ذخیره مشخصات")}</Button></div>
          <p className="text-[11.5px] text-fg-3">{L("Any later edit without re-confirming returns the specification to UNVERIFIED. Every save is audited.", "هر ویرایش بعدی بدون تأیید مجدد، وضعیت را به تأییدنشده برمی‌گرداند. هر ذخیره ثبت ممیزی می‌شود.")}</p>
        </div>
      </Card>
      <Card title={<span className="flex items-center gap-2"><Calculator size={15} />{L("Position size calculator", "محاسبه‌گر حجم")}</span>} subtitle={`${symbol} · ${L("analysis only — places no order", "فقط تحلیلی — سفارشی ثبت نمی‌کند")}`}>
        <div className="grid gap-3">
          <div className="grid grid-cols-2 gap-3">
            {([["equity", L("Account equity", "موجودی حساب")], ["risk_pct", L("Risk %", "٪ ریسک")], ["entry", L("Entry price", "قیمت ورود")], ["stop", L("Stop-loss price", "قیمت حد ضرر")]] as const).map(([k, lab]) => (
              <Field key={k} label={lab}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} value={calc[k]} onChange={(e) => setCalc({ ...calc, [k]: e.target.value })} />}</Field>))}
          </div>
          <div><Button variant="primary" icon={<Calculator size={15} />} disabledReason={calcBlock} onClick={compute}>{L("Calculate", "محاسبه")}</Button></div>
          {size && (
            <div className="grid gap-2">
              <div className="flex flex-wrap items-center gap-2"><Badge tone={STATUS_TONE[size.status]}>{size.status}</Badge><Badge tone={size.verification === "VERIFIED" ? "pos" : "warn"}>{size.verification}</Badge></div>
              <div className="grid grid-cols-2 gap-2">{[
                [L("Volume (lots)", "حجم (لات)"), size.volume ?? "—"], [L("Risk budget", "بودجه ریسک"), size.risk_budget ?? "—"],
                [L("Loss per lot at stop (incl. costs)", "زیان هر لات تا حد ضرر (با هزینه)"), size.loss_per_lot_at_stop ?? "—"], [L("Risk at this volume", "ریسک این حجم"), size.risk_at_volume ? `${size.risk_at_volume} (${size.risk_pct_at_volume}%)` : "—"],
                [L("Risk of the minimum volume", "ریسک حداقل حجم"), size.risk_pct_at_min_volume ? `${size.risk_pct_at_min_volume}%` : "—"], [L("Margin required", "مارجین لازم"), size.margin_required ?? "—"]].map(([k, v]) => (
                <div key={k} className="rounded-[12px] bg-surface-2 p-2.5"><div className="text-[11px] text-fg-3">{k}</div><div className="num mt-0.5 text-[15px] font-semibold" style={{ textAlign: "start" }}>{v}</div></div>))}</div>
              {[...size.reasons, ...(size.missing_fields.length ? [`missing: ${size.missing_fields.join(", ")}`] : [])].map((r) => <Notice key={r} tone="warn"><span dir="auto">{r}</span></Notice>)}
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
