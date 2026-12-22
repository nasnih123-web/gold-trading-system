import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Plus, Save, Trash2, XCircle } from "lucide-react";
import { useI18n } from "@/i18n";
import { Button, Card, Field, Notice, inputCls } from "@/design-system/ui";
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

export type GroupKey = "entry_long" | "entry_short" | "exit_long" | "exit_short";
export const GROUP_KEYS: GroupKey[] = ["entry_long", "entry_short", "exit_long", "exit_short"];
/** One rule group exactly as the engine evaluates it: every ALL condition AND at least one ANY condition (when present). */
export interface Group { all: Cond[]; any: Cond[] }
export type Groups = Record<GroupKey, Group>;
export interface Extras { trailing: { type: string; value: string; period: string }; exitAfterBars: string }
export const emptyGroups = (): Groups => ({ entry_long: { all: [], any: [] }, entry_short: { all: [], any: [] }, exit_long: { all: [], any: [] }, exit_short: { all: [], any: [] } });
const NO_EXTRAS: Extras = { trailing: { type: "none", value: "", period: "14" }, exitAfterBars: "" };

export function toDefinition(inds: Ind[], groups: Groups, sl: { type: string; value: string; period: string }, tp: { type: string; value: string }, extras: Extras = NO_EXTRAS) {
  const operand = (s: string) => (s.trim() !== "" && !Number.isNaN(Number(s)) ? Number(s) : s.trim());
  const conds = (cs: Cond[]) => cs.map((c) => ({ op: c.op, left: operand(c.left), right: operand(c.right) }));
  const d: Record<string, unknown> = {
    schema_version: 1,
    indicators: Object.fromEntries(inds.filter((i) => i.key.trim()).map((i) => [i.key.trim(), { type: i.type, period: Number(i.period), source: i.source }])),
    stop_loss: { type: sl.type, value: Number(sl.value), ...(sl.type === "atr" ? { period: Number(sl.period) } : {}) },
  };
  for (const k of GROUP_KEYS) {
    const g = groups[k];
    if (g.all.length || g.any.length) d[k] = { ...(g.all.length ? { all: conds(g.all) } : {}), ...(g.any.length ? { any: conds(g.any) } : {}) };
  }
  if (tp.type !== "none") d.take_profit = { type: tp.type, value: Number(tp.value) };
  if (extras.trailing.type !== "none") d.trailing_stop = { type: extras.trailing.type, value: Number(extras.trailing.value), ...(extras.trailing.type === "atr" ? { period: Number(extras.trailing.period) } : {}) };
  if (extras.exitAfterBars.trim()) d.exit_after_bars = Number(extras.exitAfterBars);
  return d;
}

type RawCond = { op: Op; left: unknown; right: unknown };
type RawGroup = { all?: RawCond[]; any?: RawCond[] } | null | undefined;
type Def = { indicators?: Record<string, { type: IndType; period: number; source?: Ind["source"] }>; entry_long?: RawGroup; entry_short?: RawGroup; exit_long?: RawGroup; exit_short?: RawGroup;
  stop_loss: { type: string; value: number; period?: number }; take_profit?: { type: string; value: number } | null;
  trailing_stop?: { type: string; value: number; period?: number } | null; exit_after_bars?: number | null };

/** Inverse of toDefinition: every group (entry and exit, ALL and ANY parts) is editable (KNOWN_ISSUES #19). */
export function fromDefinition(d: Def) {
  const rows = (cs?: RawCond[]) => (cs ?? []).map((c) => ({ op: c.op, left: String(c.left), right: String(c.right) }));
  const groups = emptyGroups();
  for (const k of GROUP_KEYS) { const g = d[k]; if (g) groups[k] = { all: rows(g.all), any: rows(g.any) }; }
  return {
    inds: Object.entries(d.indicators ?? {}).map(([key, v]) => ({ key, type: v.type, period: String(v.period), source: v.source ?? "close" })) as Ind[],
    groups,
    sl: { type: d.stop_loss.type, value: String(d.stop_loss.value), period: String(d.stop_loss.period ?? 14) },
    tp: d.take_profit ? { type: d.take_profit.type, value: String(d.take_profit.value) } : { type: "none", value: "" },
    extras: { trailing: d.trailing_stop ? { type: d.trailing_stop.type, value: String(d.trailing_stop.value), period: String(d.trailing_stop.period ?? 14) } : { type: "none", value: "", period: "14" },
      exitAfterBars: d.exit_after_bars ? String(d.exit_after_bars) : "" } as Extras,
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

function GroupEditor({ title, g, set, operands }: { title: string; g: Group; set: (g: Group) => void; operands: string[] }) {
  const { L } = useI18n();
  return (
    <div className="grid gap-2 rounded-[12px] border border-line p-3">
      <div className="text-[13px] font-semibold">{title}</div>
      <CondRows title={L("ALL of these", "همه این‌ها")} rows={g.all} set={(r) => set({ ...g, all: r })} operands={operands} />
      <CondRows title={L("AND at least ONE of these", "و دست‌کم یکی از این‌ها")} rows={g.any} set={(r) => set({ ...g, any: r })} operands={operands} />
    </div>
  );
}

export default function RulesForm() {
  const { L } = useI18n();
  const be = useBackend();
  const [name, setName] = useState("My EMA strategy");
  const [inds, setInds] = useState<Ind[]>([{ key: "fast", type: "ema", period: "20", source: "close" }, { key: "slow", type: "ema", period: "50", source: "close" }]);
  const [groups, setGroups] = useState<Groups>(() => ({ ...emptyGroups(), entry_long: { all: [{ left: "fast", op: "cross_above", right: "slow" }], any: [] }, entry_short: { all: [{ left: "fast", op: "cross_below", right: "slow" }], any: [] } }));
  const [extras, setExtras] = useState<Extras>(NO_EXTRAS);
  const setG = (k: GroupKey) => (g: Group) => setGroups((x) => ({ ...x, [k]: g }));
  const [sl, setSl] = useState({ type: "atr", value: "2", period: "14" });
  const [tp, setTp] = useState({ type: "r_multiple", value: "2" });
  const [check, setCheck] = useState<{ valid: boolean; errors: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [list, setList] = useState<StrategyRow[]>([]);
  const [target, setTarget] = useState("new");
  const [loadErr, setLoadErr] = useState<string | null>(null);
  useEffect(() => { if (be.status === "up") apiGet<StrategyRow[]>("/strategies").then(setList).catch(() => setList([])); }, [be.status]);
  const pick = (id: string) => {
    setTarget(id); setLoadErr(null); setCheck(null);
    if (id === "new") return;
    const row = list.find((r) => r.id === id);
    if (!row?.definition) { setLoadErr(L("This strategy has no definition to load.", "این استراتژی تعریفی برای بارگذاری ندارد.")); setTarget("new"); return; }
    const f = fromDefinition(row.definition as unknown as Def);
    setName(row.name); setInds(f.inds); setGroups(f.groups); setSl(f.sl); setTp(f.tp); setExtras(f.extras);
  };
  const targetRow = list.find((r) => r.id === target);
  const operands = useMemo(() => [...inds.map((i) => i.key.trim()).filter(Boolean), ...PRICES], [inds]);
  const def = toDefinition(inds, groups, sl, tp, extras);
  const offline = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.") : undefined;

  const validate = async () => { setBusy(true); try { setCheck(await apiPost<{ valid: boolean; errors: string[] }>("/strategies/validate", def)); } catch (e) { setCheck({ valid: false, errors: [(e as Error).message] }); } finally { setBusy(false); } };
  const save = async () => {
    setBusy(true);
    try {
      const v = await apiPost<{ valid: boolean; errors: string[] }>("/strategies/validate", def); setCheck(v);
      if (!v.valid) return;
      if (targetRow) {
        const v = await apiPost<{ version: number }>(`/strategies/${targetRow.id}/versions`, { definition: def, source_type: "VISUAL" });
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
        <Card title={L("Entry rules", "قوانین ورود")}>
          <div className="grid gap-3">
            <GroupEditor title={L("Buy (long) when", "خرید وقتی")} g={groups.entry_long} set={setG("entry_long")} operands={operands} />
            <GroupEditor title={L("Sell (short) when", "فروش وقتی")} g={groups.entry_short} set={setG("entry_short")} operands={operands} />
            <p className="text-[11.5px] text-fg-3">{L("Signals are read on a closed candle and filled at the next candle's open. An opposite entry signal also closes the position.", "سیگنال روی کندل بسته‌شده خوانده و در باز شدن کندل بعد اجرا می‌شود. سیگنال ورود مخالف هم پوزیشن را می‌بندد.")}</p>
          </div>
        </Card>
        <Card title={L("Exit rules (optional)", "قوانین خروج (اختیاری)")}>
          <div className="grid gap-3">
            <GroupEditor title={L("Close a long when", "بستن خرید وقتی")} g={groups.exit_long} set={setG("exit_long")} operands={operands} />
            <GroupEditor title={L("Close a short when", "بستن فروش وقتی")} g={groups.exit_short} set={setG("exit_short")} operands={operands} />
          </div>
        </Card>
        <Card title={L("Exits", "خروج")}>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Field label={L("Stop-loss type", "نوع حد ضرر")}>{(id) => <select id={id} className={inputCls} value={sl.type} onChange={(e) => setSl({ ...sl, type: e.target.value })}><option value="atr">ATR ×</option><option value="percent">%</option><option value="points">{L("Price points", "واحد قیمت")}</option></select>}</Field>
            <Field label={L("Stop value", "مقدار حد ضرر")}>{(id) => <input id={id} className={`${inputCls} num`} value={sl.value} onChange={(e) => setSl({ ...sl, value: e.target.value })} />}</Field>
            <Field label={L("Take-profit type", "نوع حد سود")}>{(id) => <select id={id} className={inputCls} value={tp.type} onChange={(e) => setTp({ ...tp, type: e.target.value })}><option value="r_multiple">R ×</option><option value="percent">%</option><option value="points">{L("Price points", "واحد قیمت")}</option><option value="none">{L("None", "ندارد")}</option></select>}</Field>
            <Field label={L("Target value", "مقدار حد سود")}>{(id) => <input id={id} className={`${inputCls} num`} disabled={tp.type === "none"} value={tp.value} onChange={(e) => setTp({ ...tp, value: e.target.value })} />}</Field>
            <Field label={L("Trailing stop", "حد ضرر متحرک")}>{(id) => <select id={id} className={inputCls} value={extras.trailing.type} onChange={(e) => setExtras({ ...extras, trailing: { ...extras.trailing, type: e.target.value } })}><option value="none">{L("None", "ندارد")}</option><option value="atr">ATR ×</option><option value="percent">%</option><option value="points">{L("Price points", "واحد قیمت")}</option></select>}</Field>
            <Field label={L("Trailing value", "مقدار متحرک")}>{(id) => <input id={id} className={`${inputCls} num`} disabled={extras.trailing.type === "none"} value={extras.trailing.value} onChange={(e) => setExtras({ ...extras, trailing: { ...extras.trailing, value: e.target.value } })} />}</Field>
            <Field label={L("Exit after N bars", "خروج پس از N کندل")}>{(id) => <input id={id} className={`${inputCls} num`} placeholder={L("off", "خاموش")} value={extras.exitAfterBars} onChange={(e) => setExtras({ ...extras, exitAfterBars: e.target.value.replace(/\D/g, "") })} />}</Field>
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
