import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Plus, Save, Trash2, XCircle } from "lucide-react";
import { useI18n } from "@/i18n";
import { Button, Card, Field, Notice, Segmented, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { apiGet, apiPost, type StrategyRow } from "@/services/api";

/** Structured rule builder: produces exactly the backend's StrategyDefinition (schema_version 1). Nothing is executed in the UI. */
type IndType = "sma" | "ema" | "rsi" | "atr" | "highest" | "lowest";
type Op = "cross_above" | "cross_below" | "gt" | "lt";
interface Ind { key: string; type: IndType; period: string; source: "open" | "high" | "low" | "close" }
interface Cond { left: string; op: Op; right: string }
const PRICES = ["close", "open", "high", "low"];
const OPS: { v: Op; en: string; fa: string }[] = [
  { v: "cross_above", en: "crosses above", fa: "از پایین قطع می‌کند" }, { v: "cross_below", en: "crosses below", fa: "از بالا قطع می‌کند" },
  { v: "gt", en: ">", fa: "بزرگ‌تر از" }, { v: "lt", en: "<", fa: "کوچک‌تر از" },
];

export function toDefinition(inds: Ind[], longC: Cond[], shortC: Cond[], logic: "all" | "any", sl: { type: string; value: string; period: string }, tp: { type: string; value: string }) {
  const operand = (s: string) => (s.trim() !== "" && !Number.isNaN(Number(s)) ? Number(s) : s.trim());
  const group = (cs: Cond[]) => (cs.length ? { [logic]: cs.map((c) => ({ op: c.op, left: operand(c.left), right: operand(c.right) })) } : undefined);
  const d: Record<string, unknown> = {
    schema_version: 1,
    indicators: Object.fromEntries(inds.filter((i) => i.key.trim()).map((i) => [i.key.trim(), { type: i.type, period: Number(i.period), source: i.source }])),
    stop_loss: { type: sl.type, value: Number(sl.value), ...(sl.type === "atr" ? { period: Number(sl.period) } : {}) },
  };
  const gl = group(longC), gs = group(shortC);
  if (gl) d.entry_long = gl;
  if (gs) d.entry_short = gs;
  if (tp.type !== "none") d.take_profit = { type: tp.type, value: Number(tp.value) };
  return d;
}

type Def = { indicators?: Record<string, { type: IndType; period: number; source?: Ind["source"] }>; entry_long?: Record<string, { op: Op; left: unknown; right: unknown }[]>;
  entry_short?: Record<string, { op: Op; left: unknown; right: unknown }[]>; stop_loss: { type: string; value: number; period?: number }; take_profit?: { type: string; value: number };
  exit_long?: unknown; exit_short?: unknown };

/** Inverse of toDefinition. Returns null when the definition uses something this form cannot show faithfully. */
export function fromDefinition(d: Def) {
  const groups = [d.entry_long, d.entry_short].filter(Boolean) as Record<string, unknown[]>[];
  const keys = new Set(groups.flatMap((g) => Object.keys(g).filter((k) => (g[k] as unknown[]).length)));
  if (keys.size > 1) return null; // mixes ALL and ANY
  const logic = (keys.values().next().value ?? "all") as "all" | "any";
  const rows = (g?: Record<string, { op: Op; left: unknown; right: unknown }[]>) => (g?.[logic] ?? []).map((c) => ({ op: c.op, left: String(c.left), right: String(c.right) }));
  return {
    inds: Object.entries(d.indicators ?? {}).map(([key, v]) => ({ key, type: v.type, period: String(v.period), source: v.source ?? "close" })) as Ind[],
    longC: rows(d.entry_long), shortC: rows(d.entry_short), logic,
    sl: { type: d.stop_loss.type, value: String(d.stop_loss.value), period: String(d.stop_loss.period ?? 14) },
    tp: d.take_profit ? { type: d.take_profit.type, value: String(d.take_profit.value) } : { type: "none", value: "" },
    exits: { ...(d.exit_long ? { exit_long: d.exit_long } : {}), ...(d.exit_short ? { exit_short: d.exit_short } : {}) },
  };
}

function CondRows({ title, rows, set, operands }: { title: string; rows: Cond[]; set: (r: Cond[]) => void; operands: string[] }) {
  const { L } = useI18n();
  return (
    <div className="grid gap-2">
      <div className="flex items-center justify-between"><span className="text-[12.5px] font-medium text-fg-2">{title}</span>
        <Button size="sm" variant="ghost" icon={<Plus size={14} />} onClick={() => set([...rows, { left: operands[0] ?? "close", op: "gt", right: "close" }])}>{L("Condition", "شرط")}</Button></div>
      {rows.length === 0 && <p className="text-[12px] text-fg-3">{L("None — this side will not trade.", "ندارد — این سمت معامله نمی‌کند.")}</p>}
      {rows.map((c, i) => (
        <div key={i} className="grid grid-cols-[1fr_1fr_1fr_auto] gap-2">
          <select aria-label="Left operand" className={inputCls} value={c.left} onChange={(e) => set(rows.map((r, j) => (j === i ? { ...r, left: e.target.value } : r)))}>{operands.map((o) => <option key={o}>{o}</option>)}</select>
          <select aria-label="Operator" className={inputCls} value={c.op} onChange={(e) => set(rows.map((r, j) => (j === i ? { ...r, op: e.target.value as Op } : r)))}>{OPS.map((o) => <option key={o.v} value={o.v}>{L(o.en, o.fa)}</option>)}</select>
          <input aria-label="Right operand (series or number)" list="gts-operands" className={`${inputCls} num`} value={c.right} onChange={(e) => set(rows.map((r, j) => (j === i ? { ...r, right: e.target.value } : r)))} />
          <Button size="sm" variant="ghost" aria-label={L("Remove condition", "حذف شرط")} icon={<Trash2 size={14} />} onClick={() => set(rows.filter((_, j) => j !== i))} />
        </div>
      ))}
    </div>
  );
}

export default function RulesForm() {
  const { L } = useI18n();
  const be = useBackend();
  const [name, setName] = useState("My EMA strategy");
  const [inds, setInds] = useState<Ind[]>([{ key: "fast", type: "ema", period: "20", source: "close" }, { key: "slow", type: "ema", period: "50", source: "close" }]);
  const [logic, setLogic] = useState<"all" | "any">("all");
  const [longC, setLongC] = useState<Cond[]>([{ left: "fast", op: "cross_above", right: "slow" }]);
  const [shortC, setShortC] = useState<Cond[]>([{ left: "fast", op: "cross_below", right: "slow" }]);
  const [sl, setSl] = useState({ type: "atr", value: "2", period: "14" });
  const [tp, setTp] = useState({ type: "r_multiple", value: "2" });
  const [check, setCheck] = useState<{ valid: boolean; errors: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [list, setList] = useState<StrategyRow[]>([]);
  const [target, setTarget] = useState("new");
  const [exits, setExits] = useState<Record<string, unknown>>({});
  const [loadErr, setLoadErr] = useState<string | null>(null);
  useEffect(() => { if (be.status === "up") apiGet<StrategyRow[]>("/strategies").then(setList).catch(() => setList([])); }, [be.status]);
  const pick = (id: string) => {
    setTarget(id); setLoadErr(null); setCheck(null);
    if (id === "new") { setExits({}); return; }
    const row = list.find((r) => r.id === id);
    const f = row?.definition ? fromDefinition(row.definition as unknown as Def) : null;
    if (!row || !f) { setLoadErr(L("This version mixes ALL and ANY groups and cannot be edited here.", "این نسخه گروه‌های «همه» و «هرکدام» را ترکیب کرده و اینجا قابل ویرایش نیست.")); setTarget("new"); return; }
    setName(row.name); setInds(f.inds); setLongC(f.longC); setShortC(f.shortC); setLogic(f.logic); setSl(f.sl); setTp(f.tp); setExits(f.exits);
  };
  const targetRow = list.find((r) => r.id === target);
  const operands = useMemo(() => [...inds.map((i) => i.key.trim()).filter(Boolean), ...PRICES], [inds]);
  const def = { ...toDefinition(inds, longC, shortC, logic, sl, tp), ...exits };
  const offline = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.") : undefined;

  const validate = async () => { setBusy(true); try { setCheck(await apiPost<{ valid: boolean; errors: string[] }>("/strategies/validate", def)); } catch (e) { setCheck({ valid: false, errors: [(e as Error).message] }); } finally { setBusy(false); } };
  const save = async () => {
    setBusy(true);
    try {
      const v = await apiPost<{ valid: boolean; errors: string[] }>("/strategies/validate", def); setCheck(v);
      if (!v.valid) return;
      if (targetRow) {
        const v = await apiPost<{ version: number }>(`/strategies/${targetRow.id}/versions`, { definition: def });
        setList(await apiGet<StrategyRow[]>("/strategies"));
        toast({ kind: "success", title: L(`Saved as version ${v.version}`, `به‌عنوان نسخه ${v.version} ذخیره شد`), body: L("Earlier versions are kept unchanged.", "نسخه‌های قبلی بدون تغییر حفظ می‌شوند.") });
        return;
      }
      const created = await apiPost<{ id: string }>("/strategies", { name, definition: def, source_type: "VISUAL" });
      const fresh = await apiGet<StrategyRow[]>("/strategies"); setList(fresh); setTarget(created.id);
      toast({ kind: "success", title: L("Strategy saved (DRAFT)", "استراتژی ذخیره شد (پیش‌نویس)"), body: L("Find it in Strategies and Backtest Lab. It cannot trade.", "در صفحه استراتژی‌ها و بک‌تست موجود است. امکان معامله ندارد.") });
    } catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };

  return (
    <div className="grid gap-3 lg:grid-cols-[1fr_340px]">
      <datalist id="gts-operands">{operands.map((o) => <option key={o} value={o} />)}</datalist>
      <div className="grid content-start gap-3">
        <Card title={L("Indicators", "اندیکاتورها")} actions={<Button size="sm" variant="ghost" icon={<Plus size={14} />} onClick={() => setInds([...inds, { key: `ind${inds.length + 1}`, type: "sma", period: "50", source: "close" }])}>{L("Indicator", "اندیکاتور")}</Button>}>
          <div className="grid gap-2">
            {inds.map((d, i) => (
              <div key={i} className="grid grid-cols-[1fr_1fr_90px_1fr_auto] gap-2">
                <input aria-label={L("Name", "نام")} className={inputCls} value={d.key} onChange={(e) => setInds(inds.map((x, j) => (j === i ? { ...x, key: e.target.value.replace(/[^a-zA-Z0-9_]/g, "") } : x)))} />
                <select aria-label={L("Type", "نوع")} className={inputCls} value={d.type} onChange={(e) => setInds(inds.map((x, j) => (j === i ? { ...x, type: e.target.value as IndType } : x)))}>{["sma", "ema", "rsi", "atr", "highest", "lowest"].map((t) => <option key={t} value={t}>{t.toUpperCase()}</option>)}</select>
                <input aria-label={L("Period", "دوره")} className={`${inputCls} num`} inputMode="numeric" value={d.period} onChange={(e) => setInds(inds.map((x, j) => (j === i ? { ...x, period: e.target.value } : x)))} />
                <select aria-label={L("Source", "منبع")} className={inputCls} value={d.source} onChange={(e) => setInds(inds.map((x, j) => (j === i ? { ...x, source: e.target.value as Ind["source"] } : x)))}>{PRICES.map((p) => <option key={p}>{p}</option>)}</select>
                <Button size="sm" variant="ghost" aria-label={L("Remove indicator", "حذف اندیکاتور")} icon={<Trash2 size={14} />} onClick={() => setInds(inds.filter((_, j) => j !== i))} />
              </div>
            ))}
          </div>
        </Card>
        <Card title={L("Entry rules", "قوانین ورود")} actions={<Segmented size="sm" label="Logic" value={logic} onChange={setLogic} options={[{ value: "all", label: L("ALL must hold", "همه برقرار") }, { value: "any", label: L("ANY holds", "هرکدام") }]} />}>
          <div className="grid gap-4">
            <CondRows title={L("Buy (long) when", "خرید وقتی")} rows={longC} set={setLongC} operands={operands} />
            <CondRows title={L("Sell (short) when", "فروش وقتی")} rows={shortC} set={setShortC} operands={operands} />
            <p className="text-[11.5px] text-fg-3">{L("Signals are read on a closed candle and filled at the next candle's open. An opposite signal closes the position.", "سیگنال روی کندل بسته‌شده خوانده و در باز شدن کندل بعد اجرا می‌شود. سیگنال مخالف پوزیشن را می‌بندد.")}</p>
          </div>
        </Card>
        <Card title={L("Exits", "خروج")}>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Field label={L("Stop-loss type", "نوع حد ضرر")}>{(id) => <select id={id} className={inputCls} value={sl.type} onChange={(e) => setSl({ ...sl, type: e.target.value })}><option value="atr">ATR ×</option><option value="percent">%</option><option value="points">{L("Price points", "واحد قیمت")}</option></select>}</Field>
            <Field label={L("Stop value", "مقدار حد ضرر")}>{(id) => <input id={id} className={`${inputCls} num`} value={sl.value} onChange={(e) => setSl({ ...sl, value: e.target.value })} />}</Field>
            <Field label={L("Take-profit type", "نوع حد سود")}>{(id) => <select id={id} className={inputCls} value={tp.type} onChange={(e) => setTp({ ...tp, type: e.target.value })}><option value="r_multiple">R ×</option><option value="percent">%</option><option value="points">{L("Price points", "واحد قیمت")}</option><option value="none">{L("None", "ندارد")}</option></select>}</Field>
            <Field label={L("Target value", "مقدار حد سود")}>{(id) => <input id={id} className={`${inputCls} num`} disabled={tp.type === "none"} value={tp.value} onChange={(e) => setTp({ ...tp, value: e.target.value })} />}</Field>
          </div>
        </Card>
      </div>
      <div className="grid content-start gap-3">
        <Card title={L("Save", "ذخیره")}>
          <div className="grid gap-3">
            <Field label={L("Save to", "ذخیره در")}>{(id) => <select id={id} className={inputCls} value={target} onChange={(e) => pick(e.target.value)}>
              <option value="new">{L("New strategy", "استراتژی جدید")}</option>{list.filter((r) => !r.archived).map((r) => <option key={r.id} value={r.id}>{r.name} (v{r.version})</option>)}</select>}</Field>
            {loadErr && <Notice tone="warn">{loadErr}</Notice>}
            {targetRow ? <p className="text-[12px] text-fg-3">{L(`Will be saved as version ${(targetRow.version ?? 0) + 1} of “${targetRow.name}”. Earlier versions stay unchanged and backtests keep pointing to the version they ran on.`, `به‌عنوان نسخه ${(targetRow.version ?? 0) + 1} از «${targetRow.name}» ذخیره می‌شود. نسخه‌های قبلی تغییر نمی‌کنند و هر بک‌تست به نسخه خودش اشاره دارد.`)}</p>
              : <Field label={L("Strategy name", "نام استراتژی")}>{(id) => <input id={id} className={inputCls} value={name} onChange={(e) => setName(e.target.value)} />}</Field>}
            {Object.keys(exits).length > 0 && <Notice tone="teal">{L("This version has exit-rule groups; they are kept as they are.", "این نسخه گروه قوانین خروج دارد؛ بدون تغییر حفظ می‌شوند.")}</Notice>}
            <div className="flex gap-2">
              <Button disabledReason={offline ?? (busy ? "…" : undefined)} onClick={validate}>{L("Validate", "اعتبارسنجی")}</Button>
              <Button variant="primary" icon={<Save size={15} />} disabledReason={offline ?? (busy ? "…" : !name.trim() ? L("Enter a name.", "نام را وارد کنید.") : undefined)} onClick={save}>{targetRow ? L("Save new version", "ذخیره نسخه جدید") : L("Save draft", "ذخیره پیش‌نویس")}</Button>
            </div>
            {check && (check.valid ? <div className="flex items-center gap-2 text-[13px] text-pos"><CheckCircle2 size={16} />{L("Valid — the backend accepts this definition", "معتبر — Backend این تعریف را می‌پذیرد")}</div>
              : <ul className="space-y-1.5" dir="ltr">{check.errors.map((m) => <li key={m} className="flex gap-2 text-[12px] text-warn"><XCircle size={13} className="mt-[3px] shrink-0" />{m}</li>)}</ul>)}
          </div>
        </Card>
        <Notice tone="teal">{L("Saved strategies are DRAFT and ANALYSIS_ONLY. They can be backtested; they cannot place orders.", "استراتژی‌های ذخیره‌شده پیش‌نویس و فقط تحلیلی‌اند. قابل بک‌تست هستند ولی سفارش ثبت نمی‌کنند.")}</Notice>
        <Card title={L("Definition sent to the backend", "تعریفی که به Backend ارسال می‌شود")}><pre dir="ltr" className="max-h-72 overflow-auto text-[11.5px] text-fg-2">{JSON.stringify(def, null, 2)}</pre></Card>
      </div>
    </div>
  );
}
