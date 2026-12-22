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
  tick_value: ["Tick value (per 1 lot / unit)", "ارزش تیک (هر لات/واحد)", "MT5: Tick value (in its currency below)"],
  min_volume: ["Minimum volume", "حداقل حجم", "MT5: Minimal volume"],
  volume_step: ["Volume step", "گام حجم", "MT5: Volume step"],
  max_volume: ["Maximum volume", "حداکثر حجم", "MT5: Maximal volume"],
  leverage: ["Leverage (1:x)", "اهرم (۱:x)", "Account leverage"],
  margin_rate: ["Margin rate (0–1, optional)", "نرخ مارجین (۰ تا ۱، اختیاری)", "Overrides leverage"],
  spread: ["Typical spread (price units)", "اسپرد معمول (واحد قیمت)", "Average spread"],
  commission_per_lot_side: ["Commission per lot per side", "کمیسیون هر لات هر طرف", "Broker fee schedule"],
};
const STATUS_TONE = { OK: "pos", BELOW_MIN_VOLUME: "warn", INSUFFICIENT_MARGIN: "neg", INCOMPLETE_SPEC: "warn", INVALID_INPUT: "neg", CURRENCY_CONVERSION_REQUIRED: "neg" } as const;
const VER_TONE = { UNVERIFIED: "warn", USER_VERIFIED: "teal", PROVIDER_VERIFIED: "pos" } as const;
const TEXT_FIELDS = ["account_currency", "tick_value_currency", "unit", "grams_per_unit", "purity", "swap_long", "swap_short"] as const;
const SWAP_LABELS = { swap_long: ["Swap long (per lot per night)", "سواپ خرید (هر لات هر شب)"], swap_short: ["Swap short (per lot per night)", "سواپ فروش (هر لات هر شب)"] } as const;
interface FxRow { base: string; quote: string; rate: string; source: string; origin: string; as_of: string }

export default function ContractSection() {
  const { L } = useI18n();
  const be = useBackend();
  const [rows, setRows] = useState<ContractSpecRow[]>([]);
  const [symbol, setSymbol] = useState("XAUUSD");
  const [profile, setProfile] = useState("default");
  const [profiles, setProfiles] = useState<string[]>(["default"]);
  const [fx, setFx] = useState<FxRow[]>([]);
  const [fxForm, setFxForm] = useState({ base: "", quote: "", rate: "", source: "" });
  const [form, setForm] = useState<Record<string, string>>({});
  const [source, setSource] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [calc, setCalc] = useState({ equity: "", entry: "", stop: "", risk_pct: "" });
  const [size, setSize] = useState<PositionSizeResult | null>(null);
  const offline = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.") : undefined;
  const cur = rows.find((r) => r.symbol === symbol);

  const pq = `profile=${encodeURIComponent(profile)}`;
  const load = useCallback(async () => {
    await apiGet<ContractSpecRow[]>(`/instruments/specs?${pq}`).then(setRows).catch(() => setRows([]));
    await apiGet<{ profile: string }[]>("/instruments/profiles").then((p) => setProfiles(Array.from(new Set(["default", ...p.map((x) => x.profile)])))).catch(() => undefined);
    await apiGet<FxRow[]>("/fx-rates").then(setFx).catch(() => setFx([]));
  }, [pq]);
  useEffect(() => { if (be.status === "up") void load(); }, [be.status, load]);
  useEffect(() => {
    if (!cur) return;
    setForm(Object.fromEntries([...SPEC_FIELDS, ...TEXT_FIELDS].map((f) => [f, (cur as unknown as Record<string, string | null>)[f] ?? ""])));
    setSource(cur.source ?? ""); setConfirm(false); setSize(null);
  }, [cur]);

  const save = async () => {
    setBusy(true);
    try {
      const body: Record<string, unknown> = Object.fromEntries([...SPEC_FIELDS, ...TEXT_FIELDS].map((f) => [f, form[f]?.trim() ? form[f].trim() : null]));
      if (!body.unit) body.unit = "LOT";
      await apiPut(`/instruments/${symbol}/spec?${pq}`, { ...body, source: source.trim() || null, confirm_verified: confirm });
      await load();
      toast({ kind: "success", title: confirm ? L("Saved as USER_VERIFIED (your confirmation)", "به‌عنوان «تأیید کاربر» ذخیره شد") : L("Saved as UNVERIFIED", "به‌عنوان تأییدنشده ذخیره شد") });
    } catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const compute = async () => {
    setBusy(true);
    try { setSize(await apiPost<PositionSizeResult>(`/instruments/${symbol}/position-size?${pq}`, calc)); }
    catch (e) { toast({ kind: "warn", title: L("Could not compute", "محاسبه نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const providerVerify = async () => {
    setBusy(true);
    try {
      const r = await apiPost<{ verification: string; mismatches: { field: string; saved: string | null; provider: string | null }[] }>(`/instruments/${symbol}/spec/provider-verify?${pq}`, {});
      await load();
      toast({ kind: r.mismatches.length ? "warn" : "success", title: r.verification, body: r.mismatches.map((m) => `${m.field}: ${m.saved} ≠ ${m.provider}`).join("; ") || L("Every sizing field matched the broker.", "همه فیلدها با بروکر یکسان بود.") });
    } catch (e) { toast({ kind: "warn", title: L("Provider check not possible", "بررسی با ارائه‌دهنده ممکن نیست"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const saveFx = async () => {
    try { await apiPut("/fx-rates", { ...fxForm, base: fxForm.base.toUpperCase(), quote: fxForm.quote.toUpperCase() }); setFxForm({ base: "", quote: "", rate: "", source: "" }); await load(); }
    catch (e) { toast({ kind: "warn", title: L("Rate not saved", "نرخ ذخیره نشد"), body: (e as Error).message }); }
  };
  const calcBlock = offline ?? (Object.values(calc).some((v) => !v.trim()) ? L("Fill equity, entry, stop and risk %.", "سرمایه، ورود، حد ضرر و ٪ ریسک را پر کنید.") : busy ? "…" : undefined);

  return (
    <div className="mt-3 grid gap-3 xl:grid-cols-[1.4fr_1fr]">
      <Card title={<span className="flex items-center gap-2"><FileCheck2 size={15} />{L("Contract specification", "مشخصات قرارداد")}</span>}
        subtitle={L("Broker-specific. Copy each value from your broker's own symbol specification.", "وابسته به بروکر. هر مقدار را از مشخصات نماد بروکر خودتان وارد کنید.")}
        actions={cur && <Badge tone={VER_TONE[cur.verification]}>{cur.verification}</Badge>}>
        <div className="grid gap-3">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            <Field label={L("Symbol", "نماد")}>{(id) => <select id={id} className={inputCls} value={symbol} onChange={(e) => setSymbol(e.target.value)}>{(rows.length ? rows.map((r) => r.symbol) : ["XAUUSD"]).map((s) => <option key={s}>{s}</option>)}</select>}</Field>
            <Field label={L("Profile (broker / account)", "پروفایل (بروکر/حساب)")} hint={L("Type a new name to create one", "برای ساخت، نام جدید بنویسید")}>{(id) => <><input id={id} list="gts-profiles" className={inputCls} value={profile} onChange={(e) => setProfile(e.target.value || "default")} /><datalist id="gts-profiles">{profiles.map((p) => <option key={p} value={p} />)}</datalist></>}</Field>
            <Field label={L("Volume unit", "واحد حجم")} hint={L("Iranian gold: gram / mesghal (4.608 g) / coin", "طلای ایران: گرم / مثقال (۴٫۶۰۸ گرم) / سکه")}>{(id) => <select id={id} className={inputCls} value={form.unit || "LOT"} onChange={(e) => setForm({ ...form, unit: e.target.value })}>{["LOT", "GRAM", "MESGHAL", "COIN", "OUNCE"].map((u) => <option key={u}>{u}</option>)}</select>}</Field>
            <Field label={L("Account currency", "ارز حساب")}>{(id) => <input id={id} className={inputCls} placeholder="USD / IRR" value={form.account_currency ?? ""} onChange={(e) => setForm({ ...form, account_currency: e.target.value.toUpperCase() })} />}</Field>
            <Field label={L("Tick value currency", "ارز ارزش تیک")} hint={L("Empty = same as account", "خالی = همان ارز حساب")}>{(id) => <input id={id} className={inputCls} value={form.tick_value_currency ?? ""} onChange={(e) => setForm({ ...form, tick_value_currency: e.target.value.toUpperCase() })} />}</Field>
            {(form.unit === "COIN" || form.unit === "MESGHAL") && <Field label={L("Grams per unit", "گرم در هر واحد")} hint={L("From the mint / market spec", "از مشخصات ضرابخانه/بازار")}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} value={form.grams_per_unit ?? ""} onChange={(e) => setForm({ ...form, grams_per_unit: e.target.value })} />}</Field>}
            {SPEC_FIELDS.map((f) => (
              <Field key={f} label={L(LABELS[f][0], LABELS[f][1])} hint={LABELS[f][2]}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} placeholder={L("not set", "تعیین نشده")} value={form[f] ?? ""} onChange={(e) => setForm({ ...form, [f]: e.target.value })} />}</Field>
            ))}
            {(["swap_long", "swap_short"] as const).map((f) => (
              <Field key={f} label={L(SWAP_LABELS[f][0], SWAP_LABELS[f][1])} hint={L("In the tick value currency; negative = a cost", "به ارز ارزش تیک؛ منفی = هزینه")}>{(id) => <input id={id} dir="ltr" inputMode="decimal" className={`${inputCls} num`} placeholder={L("not set", "تعیین نشده")} value={form[f] ?? ""} onChange={(e) => setForm({ ...form, [f]: e.target.value })} />}</Field>
            ))}
          </div>
          {cur?.conversion_missing && <Notice tone="neg">{L("Tick value and account currencies differ: add an explicit FX rate below. Until then nothing is sized or approved.", "ارز ارزش تیک و ارز حساب متفاوت است: نرخ تبدیل صریح را پایین اضافه کنید. تا آن زمان هیچ محاسبه یا تأییدی انجام نمی‌شود.")}</Notice>}
          {cur?.cross_currency && cur.fx_rate && <Notice tone="teal">{L(`Explicit FX rate in use: 1 ${cur.tick_value_currency} = ${cur.fx_rate} ${cur.account_currency}`, `نرخ تبدیل صریح: ۱ ${cur.tick_value_currency} = ${cur.fx_rate} ${cur.account_currency}`)}</Notice>}
          {cur && cur.missing_for_sizing.length > 0 && <Notice tone="warn">{L("Missing for position sizing: ", "برای محاسبه حجم کم است: ")}<span dir="ltr">{cur.missing_for_sizing.join(", ")}</span></Notice>}
          <Field label={L("Where you checked these values", "منبع بررسی این مقادیر")}>{(id) => <input id={id} className={inputCls} placeholder={L("e.g. MT5 → Symbol → Specification, account type, date", "مثلاً MT5 ← Symbol ← Specification، نوع حساب، تاریخ")} value={source} onChange={(e) => setSource(e.target.value)} />}</Field>
          <label className="flex items-start gap-2 text-[12.5px] text-fg-2"><input type="checkbox" className="mt-1" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            {L("I confirm these values match my broker's specification (USER_VERIFIED - your own statement; requires every sizing and margin field and a source).", "تأیید می‌کنم این مقادیر با مشخصات بروکر من یکسان است («تأیید کاربر» - اظهار خود شما؛ همه فیلدهای حجم و مارجین و منبع لازم است).")}</label>
          <div className="flex flex-wrap gap-2"><Button variant="primary" icon={<Save size={15} />} disabledReason={offline ?? (busy ? "…" : undefined)} onClick={save}>{L("Save specification", "ذخیره مشخصات")}</Button>
            <Button icon={<FileCheck2 size={15} />} disabledReason={offline ?? (!cur?.exists ? L("Save first", "ابتدا ذخیره کنید") : busy ? "…" : undefined)} onClick={providerVerify}>{L("Verify with broker (MT5)", "تطبیق با بروکر (MT5)")}</Button></div>
          <p className="text-[11.5px] text-fg-3">{L("PROVIDER_VERIFIED is only set when a configured broker connector reports identical values. Any later edit returns the specification to UNVERIFIED. Every save is audited.", "وضعیت «تأیید ارائه‌دهنده» فقط وقتی ثبت می‌شود که اتصال بروکرِ پیکربندی‌شده دقیقاً همین مقادیر را گزارش کند. هر ویرایش بعدی وضعیت را به تأییدنشده برمی‌گرداند. هر ذخیره ثبت ممیزی می‌شود.")}</p>
          <div className="rounded-[12px] border border-line p-3">
            <div className="mb-2 text-[12.5px] font-semibold">{L("Explicit FX rates (1 base = rate quote)", "نرخ‌های تبدیل صریح (۱ پایه = نرخ × مقابل)")}</div>
            {fx.length ? <ul className="mb-2 grid gap-1 text-[12px]">{fx.map((r) => <li key={r.base + r.quote} className="num flex justify-between" dir="ltr"><span>1 {r.base} = {r.rate} {r.quote}</span><span className="text-fg-3">{r.source} · {r.origin}</span></li>)}</ul> : <p className="mb-2 text-[12px] text-fg-3">{L("No rates saved.", "نرخی ذخیره نشده است.")}</p>}
            <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
              {(["base", "quote", "rate", "source"] as const).map((k) => <input key={k} aria-label={k} placeholder={k} dir="ltr" className={`${inputCls} ${k === "source" ? "md:col-span-1" : ""}`} value={fxForm[k]} onChange={(e) => setFxForm({ ...fxForm, [k]: e.target.value })} />)}
              <Button size="sm" disabledReason={offline ?? (!fxForm.base || !fxForm.quote || !fxForm.rate || fxForm.source.length < 3 ? L("Fill all four", "هر چهار را پر کنید") : undefined)} onClick={saveFx}>{L("Save rate", "ذخیره نرخ")}</Button>
            </div>
          </div>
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
              <div className="flex flex-wrap items-center gap-2"><Badge tone={STATUS_TONE[size.status]}>{size.status}</Badge><Badge tone={VER_TONE[size.verification]}>{size.verification}</Badge>{size.conversion && <Badge tone="teal">FX {size.conversion.from}→{size.conversion.to} @ {size.conversion.rate}</Badge>}{size.status === "OK" && <Badge tone={size.approvable ? "pos" : "warn"}>{size.approvable ? L("approvable", "قابل تأیید") : L("not approvable", "غیرقابل تأیید")}</Badge>}</div>
              <div className="grid grid-cols-2 gap-2">{[
                [`${L("Volume", "حجم")} (${size.volume_unit ?? "LOT"})`, size.volume ?? "—"], [L("Risk budget", "بودجه ریسک"), size.risk_budget ?? "—"],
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
