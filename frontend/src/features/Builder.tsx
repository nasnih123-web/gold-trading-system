import { useMemo, useState } from "react";
import RulesForm from "./RulesForm";
import FlowCanvas from "./builder/FlowCanvas";
import { CheckCircle2, ShieldAlert, Sparkles, XCircle } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, Notice, PageHeader, Segmented, Tabs, inputCls } from "@/design-system/ui";
import { useBackend } from "@/hooks/useBackend";
import { apiPost } from "@/services/api";
import { toast } from "@/design-system/toast";

const SAMPLES: Record<string, string> = {
  pine: `//@version=5\nstrategy("EMA Cross", overlay=true)\nfast = ta.ema(close, 50)\nslow = ta.ema(close, 200)\nif ta.crossover(fast, slow)\n    strategy.entry("L", strategy.long)\nif ta.crossunder(fast, slow)\n    strategy.close("L")`,
  mql5: `#property strict\ninput double Lots = 0.01;\nint OnInit() { return(INIT_SUCCEEDED); }\nvoid OnTick() {\n   double fast = iMA(_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);\n   // trade logic...\n}`,
  dsl: `strategy "London Breakout" v3\ninstrument XAUUSD timeframe M15\nentry long when close > session_high("asia") and trend("H4") == up\nstop_loss swing_low(5)\ntake_profit r_multiple(2)\nrisk per_trade from policy`,
};
const KW = /\b(strategy|input|if|else|void|int|double|return|entry|when|and|or|stop_loss|take_profit|risk|instrument|timeframe|true|false)\b/g;

function validate(lang: string, src: string): { ok: boolean; msgs: string[] } {
  const msgs: string[] = [];
  if (lang === "pine") { if (!/\/\/@version=\d/.test(src)) msgs.push("Missing //@version directive"); if (!/strategy\(/.test(src)) msgs.push("No strategy() declaration (indicator scripts are not convertible)"); if (/request\.security\(/.test(src)) msgs.push("request.security(): multi-symbol data — needs manual mapping"); }
  if (lang === "mql5") { if (!/OnTick\s*\(/.test(src)) msgs.push("No OnTick() handler found"); if (/OrderSend|CTrade/.test(src)) msgs.push("Contains order functions — will never be executed by this app"); if (/#import|DLL/i.test(src)) msgs.push("DLL import detected — rejected for security"); }
  if (lang === "dsl") { if (!/^strategy\s+"/m.test(src)) msgs.push('Missing: strategy "Name"'); if (!/stop_loss/.test(src)) msgs.push("Missing stop_loss"); if (!/entry/.test(src)) msgs.push("Missing entry rule"); }
  const open = (src.match(/[({[]/g) ?? []).length, close = (src.match(/[)}\]]/g) ?? []).length;
  if (open !== close) msgs.push(`Unbalanced brackets (${open} open, ${close} close)`);
  return { ok: msgs.length === 0, msgs };
}

interface Mql5Finding { severity: string; line: number; code: string; message: string }
interface Mql5Result { executed: boolean; convertible: boolean; findings: Mql5Finding[]; handlers: { name: string }[]; inputs: { name: string; type: string; default: string }[];
  suggested_indicators: { type: string; period: number; source: string; line: number }[]; summary: { blocked: boolean; has_trading_calls: boolean } }
const SEV_TONE: Record<string, "neg" | "warn" | "teal" | undefined> = { BLOCKED: "neg", TRADING: "warn", UNKNOWN: "warn", INFO: undefined };

export function Mql5Report({ r }: { r: Mql5Result }) {
  const { L } = useI18n();
  return (
    <div className="mt-3 grid gap-2 text-[12px]" data-testid="mql5-report">
      <div className="flex flex-wrap gap-1.5">
        <Badge tone="neg">{L("not convertible", "غیرقابل تبدیل")}</Badge><Badge>{L("never executed", "هرگز اجرا نمی‌شود")}</Badge>
        {r.summary.blocked && <Badge tone="neg">{L("contains blocked code", "شامل کد مسدود")}</Badge>}
        {r.summary.has_trading_calls && <Badge tone="warn">{L("order functions", "توابع سفارش")}</Badge>}
      </div>
      <ul dir="ltr" className="grid gap-1">{r.findings.map((f, i) => <li key={i} className={SEV_TONE[f.severity] === "neg" ? "text-neg" : SEV_TONE[f.severity] === "warn" ? "text-warn" : "text-fg-3"}>L{f.line} · <b>{f.severity}</b> {f.message}</li>)}</ul>
      {r.suggested_indicators.length > 0 && <div dir="ltr" className="text-fg-3">{L("Indicator hints", "راهنمای اندیکاتور")}: {r.suggested_indicators.map((s) => `${s.type}(${s.period}, ${s.source})`).join(", ")}</div>}
    </div>
  );
}

interface PineResult { definition: Record<string, unknown> | null; valid: boolean; errors: string[]; unsupported: { line: number; text: string; reason: string }[]; notes: string[] }

function CodeEditor() {
  const { L } = useI18n();
  const [lang, setLang] = useState("dsl");
  const [src, setSrc] = useState(SAMPLES.dsl);
  const [prev] = useState(SAMPLES.dsl);
  const [compare, setCompare] = useState(false);
  const v = validate(lang, src);
  const be = useBackend();
  const [conv, setConv] = useState<PineResult | null>(null);
  const [name, setName] = useState("Converted from Pine");
  const [mq, setMq] = useState<Mql5Result | null>(null);
  const analyzeMql5 = async () => { try { setMq(await apiPost<Mql5Result>("/strategy-builder/mql5/analyze", { source: src })); } catch (e) { toast({ kind: "warn", title: L("Analysis failed", "تحلیل ناموفق"), body: (e as Error).message }); } };
  const convert = async () => { try { setConv(await apiPost<PineResult>("/strategies/convert/pine", { source: src })); } catch (e) { toast({ kind: "warn", title: L("Conversion failed", "تبدیل ناموفق"), body: (e as Error).message }); } };
  const saveConv = async () => {
    if (!conv?.valid) return;
    try { await apiPost("/strategies", { name, definition: conv.definition, source_type: "PINE", source_code: src }); toast({ kind: "success", title: L("Saved as a DRAFT strategy (PINE)", "به‌عنوان استراتژی پیش‌نویس (PINE) ذخیره شد"), body: L("Review the default stop loss before backtesting.", "پیش از بک‌تست حد ضرر پیش‌فرض را بازبینی کنید.") }); }
    catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); }
  };
  const html = src.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/(\/\/.*)$/gm, '<span style="color:var(--text-3)">$1</span>').replace(/("[^"]*")/g, '<span style="color:var(--teal)">$1</span>').replace(KW, '<span style="color:var(--gold)">$1</span>').replace(/\b(\d+(\.\d+)?)\b/g, '<span style="color:var(--warn)">$1</span>');
  const diff = useMemo(() => { const a = prev.split("\n"), b = src.split("\n"); return b.map((l, i) => ({ l, changed: a[i] !== l })); }, [prev, src]);
  return (
    <div className="grid gap-3 lg:grid-cols-[1fr_300px]">
      <Card title={L("Source", "کد منبع")} actions={<Segmented label="Language" size="sm" value={lang} onChange={(x) => { setLang(x); setSrc(SAMPLES[x]); }} options={[{ value: "pine", label: "Pine Script" }, { value: "mql5", label: "MQL5" }, { value: "dsl", label: "GTS DSL" }]} />} bodyClass="p-0">
        <div dir="ltr" className="relative h-[420px] overflow-auto font-mono text-[12.5px] leading-[20px]">
          <pre aria-hidden className="pointer-events-none absolute inset-0 m-0 whitespace-pre p-4" dangerouslySetInnerHTML={{ __html: html + "\n" }} />
          <textarea aria-label="Strategy source code" spellCheck={false} value={src} onChange={(e) => setSrc(e.target.value)} className="absolute inset-0 h-full w-full resize-none whitespace-pre bg-transparent p-4 text-transparent caret-[var(--gold)] focus:outline-none" />
        </div>
      </Card>
      <div className="grid content-start gap-3">
        <Card title={L("Static validation", "اعتبارسنجی ایستا")}>
          {v.ok ? <div className="flex items-center gap-2 text-[13px] text-pos"><CheckCircle2 size={16} />{L("No issues found", "مشکلی یافت نشد")}</div>
            : <ul className="space-y-1.5" dir="ltr">{v.msgs.map((m) => <li key={m} className="flex gap-2 text-[12px] text-warn"><XCircle size={13} className="mt-[3px] shrink-0" />{m}</li>)}</ul>}
        </Card>
        <Notice tone="neg" icon={<ShieldAlert size={16} className="mt-[2px] shrink-0" />}>{L("Imported code is parsed as text only and never executed. Pine Script can be partially converted to the internal rule DSL; MQL5 is analysed statically only.", "کد وارداتی فقط به‌صورت متن تحلیل می‌شود و هرگز اجرا نمی‌شود. Pine Script به‌طور جزئی به DSL قوانین داخلی تبدیل می‌شود؛ MQL5 فقط ایستا تحلیل می‌شود.")}</Notice>
        {lang === "pine" && <Card title={L("Convert to rules (partial)", "تبدیل به قوانین (جزئی)")}>
          <Button variant="primary" disabledReason={be.status !== "up" ? L("Backend offline", "Backend آفلاین") : undefined} onClick={convert}>{L("Convert", "تبدیل")}</Button>
          {conv && <div className="mt-3 grid gap-2 text-[12px]">
            <div>{conv.valid ? <Badge tone="pos">{L("valid draft", "پیش‌نویس معتبر")}</Badge> : <Badge tone="neg">{L("not convertible", "غیرقابل تبدیل")}</Badge>}</div>
            {conv.errors.map((e) => <div key={e} className="text-warn" dir="ltr">{e}</div>)}
            {conv.unsupported.length > 0 && <div><div className="font-semibold">{L("Not converted", "تبدیل نشده")}:</div><ul dir="ltr" className="list-disc ps-4 text-fg-3">{conv.unsupported.map((u) => <li key={u.line + u.text}>L{u.line}: {u.text} — {u.reason}</li>)}</ul></div>}
            {conv.notes.map((n) => <Notice key={n} tone="warn"><span dir="ltr">{n}</span></Notice>)}
            {conv.valid && <><input aria-label={L("Strategy name", "نام استراتژی")} className={inputCls} value={name} onChange={(e) => setName(e.target.value)} /><Button size="sm" onClick={saveConv}>{L("Save as strategy", "ذخیره به‌عنوان استراتژی")}</Button></>}
          </div>}
        </Card>}
        {lang === "mql5" && <Card title={L("MQL5 static analysis", "تحلیل ایستای MQL5")}>
          <Button variant="primary" disabledReason={be.status !== "up" ? L("Backend offline", "Backend آفلاین") : undefined} onClick={analyzeMql5}>{L("Analyse", "تحلیل")}</Button>
          {mq && <Mql5Report r={mq} />}
        </Card>}
        <Card title={L("Version comparison", "مقایسه نسخه")} actions={<Button size="sm" variant="ghost" onClick={() => setCompare((c) => !c)}>{compare ? L("Hide", "پنهان") : L("Show", "نمایش")}</Button>}>
          {compare ? <pre dir="ltr" className="max-h-48 overflow-auto text-[11.5px]">{diff.map((d, i) => <div key={i} className={d.changed ? "bg-[var(--warn-soft)] text-warn" : "text-fg-3"}>{d.changed ? "~ " : "  "}{d.l}</div>)}</pre>
            : <p className="text-[12px] text-fg-3">{L("Compares the editor with the last saved version.", "ویرایشگر را با آخرین نسخه ذخیره‌شده مقایسه می‌کند.")}</p>}
        </Card>
      </div>
    </div>
  );
}

function Natural() {
  const { L, lang } = useI18n();
  const [text, setText] = useState(lang === "fa" ? "وقتی EMA بیست از EMA پنجاه به بالا عبور کرد خرید کن؛ وقتی به پایین عبور کرد بفروش. حد ضرر دو برابر ATR چهارده، حد سود دو برابر ریسک." : "Buy when EMA 20 crosses above EMA 50; sell when it crosses below. Stop at 2x ATR(14), target 2R.");
  const be = useBackend();
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<{ json: string; valid: boolean | null; errors: string[]; model?: string; removed?: string[] } | null>(null);
  interface NlOut { valid: boolean; definition: unknown; errors: string[]; removed_fields: string[]; provider: string; model: string; saved: { strategy_id: string; version: number } | null }
  const run = async (save: boolean) => {
    setBusy(true);
    try {
      const r = await apiPost<NlOut>("/strategy-builder/nl/draft", { text, save, name: "AI draft" }, 120000);
      setDraft({ json: r.definition ? JSON.stringify(r.definition, null, 1) : "", valid: r.valid, errors: r.errors, model: `${r.provider} · ${r.model}`, removed: r.removed_fields });
      if (r.saved) toast({ kind: "success", title: L("Saved as a DRAFT strategy for review", "به‌عنوان استراتژی پیش‌نویس برای بازبینی ذخیره شد") });
    } catch (e) { setDraft({ json: "", valid: null, errors: [(e as Error).message] }); } finally { setBusy(false); }
  };
  const generate = () => run(false);
  const saveDraft = () => run(true);
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Card title={L("Describe your rules", "قوانین را توصیف کنید")}>
        <textarea aria-label="Rules in natural language" value={text} onChange={(e) => setText(e.target.value)} rows={9} className={`${inputCls} h-auto py-2 leading-7`} />
        <div className="mt-3 flex gap-2"><Button variant="primary" icon={<Sparkles size={15} />} disabledReason={be.status !== "up" ? L("Backend offline", "Backend آفلاین") : busy ? "…" : undefined} onClick={generate}>{L("Generate structured draft (AI)", "تولید پیش‌نویس ساختاریافته (AI)")}</Button></div>
        <p className="mt-2 text-[11.5px] text-fg-3">{L("Needs an AI provider key (Settings → AI Providers). The draft is validated by the backend and saved only when you choose.", "نیازمند کلید ارائه‌دهنده AI است (تنظیمات ← ارائه‌دهندگان AI). پیش‌نویس توسط Backend اعتبارسنجی و فقط با انتخاب شما ذخیره می‌شود.")}</p>
      </Card>
      <Card title={L("Structured draft", "پیش‌نویس ساختاریافته")} subtitle={L("Editable and validated before use", "قبل از استفاده قابل ویرایش و اعتبارسنجی است")}>
        {!draft && <Notice tone="teal">{L("The AI drafts a rule definition in the internal schema; it must pass validation before it can be saved, and it never trades.", "AI یک تعریف قانون در قالب داخلی پیش‌نویس می‌کند؛ پیش از ذخیره باید اعتبارسنجی شود و هرگز معامله نمی‌کند.")}</Notice>}
        {draft && <>
          <div className="flex flex-wrap gap-2">{draft.valid === true && <Badge tone="pos">{L("valid", "معتبر")}</Badge>}{draft.valid === false && <Badge tone="neg">{L("invalid", "نامعتبر")}</Badge>}{draft.model && <Badge>{draft.model}</Badge>}</div>
          {draft.errors.map((e) => <div key={e} className="mt-1 text-[12px] text-warn" dir="auto">{e}</div>)}
          {!!draft.removed?.length && <Notice tone="warn">{L("Removed from the AI answer (the AI cannot set risk, sizing or orders)", "از پاسخ AI حذف شد (AI نمی‌تواند ریسک، حجم یا سفارش تعیین کند)")}: <span dir="ltr">{draft.removed.join(", ")}</span></Notice>}
          {draft.json && <pre dir="ltr" className="mt-3 max-h-72 overflow-auto rounded-[12px] bg-surface-2 p-3 text-[12px] text-fg-2">{draft.json}</pre>}
          {draft.valid && <div className="mt-2"><Button size="sm" onClick={saveDraft}>{L("Save as DRAFT version (asks the AI again)", "ذخیره نسخه پیش‌نویس (درخواست مجدد از AI)")}</Button></div>}
        </>}
        <div className="mt-2"><Badge>{L("schema: shared/schemas/Strategy.schema.json", "قالب: shared/schemas/Strategy.schema.json")}</Badge></div>
      </Card>
    </div>
  );
}

export default function Builder() {
  const { L, t } = useI18n();
  const [tab, setTab] = useState("rules");
  return (
    <div>
      <PageHeader title={t("builder")} demo={false} subtitle={L("Every source (rules, flow canvas, Pine, AI draft) is validated by the backend into the same rule schema. Imported code is never executed.", "همه منابع (قوانین، بوم جریان، Pine، پیش‌نویس AI) در Backend به یک قالب قوانین اعتبارسنجی می‌شوند. کد وارداتی هرگز اجرا نمی‌شود.")} />
      <div className="mb-3"><Tabs label="Builder mode" value={tab} onChange={setTab} tabs={[{ value: "rules", label: L("Rule Builder", "سازنده قوانین") }, { value: "visual", label: L("Flow canvas", "بوم جریان") }, { value: "code", label: L("Code Editor", "ویرایشگر کد") }, { value: "nl", label: L("Natural Language", "زبان طبیعی") }]} /></div>
      {tab === "rules" ? <RulesForm /> : tab === "visual" ? <FlowCanvas /> : tab === "code" ? <CodeEditor /> : <Natural />}
    </div>
  );
}
