import { useMemo, useRef, useState } from "react";
import RulesForm from "./RulesForm";
import { CheckCircle2, Plus, ShieldAlert, Sparkles, Trash2, XCircle } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, FutureButton, Notice, PageHeader, Segmented, Tabs, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";

interface Node { id: string; kind: "indicator" | "price" | "timeframe" | "logic" | "entry" | "exit" | "risk"; label: string; x: number; y: number }
interface Edge { from: string; to: string }
const PALETTE: { kind: Node["kind"]; label: string; color: string }[] = [
  { kind: "indicator", label: "EMA(50) > EMA(200)", color: "var(--teal)" }, { kind: "indicator", label: "RSI(14) < 30", color: "var(--teal)" },
  { kind: "price", label: "Close breaks Asian high", color: "var(--gold)" }, { kind: "price", label: "Price in FVG", color: "var(--gold)" },
  { kind: "timeframe", label: "H4 trend = up", color: "var(--warn)" }, { kind: "logic", label: "AND", color: "var(--text-2)" }, { kind: "logic", label: "OR", color: "var(--text-2)" },
  { kind: "entry", label: "Enter LONG", color: "var(--pos)" }, { kind: "exit", label: "Exit at 2R / opposite signal", color: "var(--neg)" },
  { kind: "risk", label: "SL = swing low · risk ≤ policy", color: "var(--neg)" },
];
const color = (k: Node["kind"]) => PALETTE.find((p) => p.kind === k)!.color;

function Visual() {
  const { L } = useI18n();
  const [nodes, setNodes] = useState<Node[]>([
    { id: "n1", kind: "timeframe", label: "H4 trend = up", x: 20, y: 40 }, { id: "n2", kind: "price", label: "Close breaks Asian high", x: 20, y: 150 },
    { id: "n3", kind: "logic", label: "AND", x: 230, y: 95 }, { id: "n4", kind: "entry", label: "Enter LONG", x: 430, y: 40 }, { id: "n5", kind: "risk", label: "SL = swing low · risk ≤ policy", x: 430, y: 150 },
  ]);
  const [edges, setEdges] = useState<Edge[]>([{ from: "n1", to: "n3" }, { from: "n2", to: "n3" }, { from: "n3", to: "n4" }, { from: "n3", to: "n5" }]);
  const [link, setLink] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const drag = useRef<{ id: string; dx: number; dy: number } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const W = 175, H = 44;
  const add = (p: (typeof PALETTE)[number]) => setNodes((n) => [...n, { id: `n${Date.now()}`, kind: p.kind, label: p.label, x: 40 + (n.length % 4) * 40, y: 230 + (n.length % 3) * 20 }]);
  const issues = useMemo(() => {
    const out: string[] = [];
    if (!nodes.some((n) => n.kind === "entry")) out.push(L("Missing an entry rule", "قانون ورود وجود ندارد"));
    if (!nodes.some((n) => n.kind === "risk")) out.push(L("Missing stop-loss / risk node", "گره حد ضرر/ریسک وجود ندارد"));
    nodes.filter((n) => !edges.some((e) => e.from === n.id || e.to === n.id)).forEach((n) => out.push(`${L("Unconnected node", "گره بدون اتصال")}: ${n.label}`));
    return out;
  }, [nodes, edges, L]);
  return (
    <div className="grid gap-3 lg:grid-cols-[230px_1fr_260px]">
      <Card title={L("Node library", "کتابخانه گره‌ها")} bodyClass="p-2">
        {PALETTE.map((p) => <button key={p.label} type="button" onClick={() => add(p)} className="mb-1 flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-start text-[12.5px] hover:bg-surface-2"><span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: p.color }} /><span className="truncate">{p.label}</span><Plus size={13} className="ms-auto text-fg-3" /></button>)}
      </Card>
      <div ref={box} dir="ltr" className="panel relative h-[460px] overflow-hidden" style={{ backgroundImage: "radial-gradient(var(--border) 1px, transparent 1px)", backgroundSize: "18px 18px" }}
        onPointerMove={(e) => { if (!drag.current || !box.current) return; const r = box.current.getBoundingClientRect(); const d = drag.current; setNodes((ns) => ns.map((n) => n.id === d.id ? { ...n, x: Math.max(0, e.clientX - r.left - d.dx), y: Math.max(0, e.clientY - r.top - d.dy) } : n)); }}
        onPointerUp={() => { drag.current = null; }}>
        <svg className="pointer-events-none absolute inset-0 h-full w-full">
          {edges.map((e, i) => { const a = nodes.find((n) => n.id === e.from), b = nodes.find((n) => n.id === e.to); if (!a || !b) return null;
            const x1 = a.x + W, y1 = a.y + H / 2, x2 = b.x, y2 = b.y + H / 2;
            return <path key={i} d={`M${x1},${y1} C${x1 + 60},${y1} ${x2 - 60},${y2} ${x2},${y2}`} stroke="var(--border-strong)" strokeWidth="2" fill="none" />; })}
        </svg>
        {nodes.map((n) => (
          <div key={n.id} role="button" tabIndex={0} aria-label={`Node ${n.label}`} aria-pressed={selected === n.id}
            onPointerDown={(e) => { (e.target as HTMLElement).setPointerCapture?.(e.pointerId); drag.current = { id: n.id, dx: e.nativeEvent.offsetX, dy: e.nativeEvent.offsetY }; setSelected(n.id); }}
            onKeyDown={(e) => { if (e.key === "Delete") { setNodes((ns) => ns.filter((x) => x.id !== n.id)); setEdges((es) => es.filter((x) => x.from !== n.id && x.to !== n.id)); } }}
            className={`absolute flex cursor-grab select-none items-center gap-2 rounded-[12px] border bg-surface-2 px-3 text-[12px] shadow-md active:cursor-grabbing ${selected === n.id ? "border-gold" : "border-line"}`}
            style={{ left: n.x, top: n.y, width: W, height: H }}>
            <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: color(n.kind) }} />
            <span className="flex-1 truncate">{n.label}</span>
            <button type="button" aria-label="Connect" title={L("Click here, then click a target node's input", "اینجا و سپس ورودی گره مقصد را کلیک کنید")} onPointerDown={(e) => e.stopPropagation()} onClick={() => setLink(n.id)}
              className={`absolute -end-2 top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border-2 ${link === n.id ? "border-gold bg-gold" : "border-line-strong bg-surface"}`} />
            <button type="button" aria-label="Input" onPointerDown={(e) => e.stopPropagation()} onClick={() => { if (link && link !== n.id) { setEdges((es) => [...es, { from: link, to: n.id }]); setLink(null); } }}
              className="absolute -start-2 top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border-2 border-line-strong bg-surface" />
          </div>
        ))}
        <div className="absolute bottom-2 start-2 text-[11px] text-fg-3">{L("Drag to move · ● right then ● left to connect · Delete removes selected", "برای جابه‌جایی بکشید · برای اتصال ابتدا ● راست و سپس ● چپ · Delete حذف")}</div>
      </div>
      <Card title={L("Validation", "اعتبارسنجی")}>
        {issues.length ? <ul className="space-y-1.5">{issues.map((i) => <li key={i} className="flex items-start gap-2 text-[12.5px] text-warn"><XCircle size={14} className="mt-[3px] shrink-0" />{i}</li>)}</ul>
          : <div className="flex items-center gap-2 text-[13px] text-pos"><CheckCircle2 size={16} />{L("Structure is valid", "ساختار معتبر است")}</div>}
        <div className="mt-4 grid gap-2">
          <Button icon={<Trash2 size={14} />} disabled={!selected} onClick={() => { setNodes((ns) => ns.filter((x) => x.id !== selected)); setEdges((es) => es.filter((x) => x.from !== selected && x.to !== selected)); setSelected(null); }}>{L("Delete selected", "حذف انتخاب‌شده")}</Button>
          <Button variant="primary" onClick={() => toast({ kind: "info", title: L("The flow canvas is a preview", "بوم جریان فقط پیش‌نمایش است"), body: L("Use the Rule Builder tab to save a real, backtestable strategy.", "برای ذخیره استراتژی واقعی و قابل بک‌تست از تب «سازنده قوانین» استفاده کنید.") })}>{L("Save draft", "ذخیره پیش‌نویس")}</Button>
          <FutureButton>{L("Send to Backtest", "ارسال به بک‌تست")}</FutureButton>
        </div>
      </Card>
    </div>
  );
}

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

function CodeEditor() {
  const { L } = useI18n();
  const [lang, setLang] = useState("dsl");
  const [src, setSrc] = useState(SAMPLES.dsl);
  const [prev] = useState(SAMPLES.dsl);
  const [compare, setCompare] = useState(false);
  const v = validate(lang, src);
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
        <Notice tone="neg" icon={<ShieldAlert size={16} className="mt-[2px] shrink-0" />}>{L("Imported code is parsed as text only. It is never executed — not in Phase 0, and later only inside an isolated sandbox after conversion to the internal DSL.", "کد وارداتی فقط به‌صورت متن تحلیل می‌شود و هرگز اجرا نمی‌شود — در فاز صفر هرگز، و بعدها فقط در محیط ایزوله پس از تبدیل به DSL داخلی.")}</Notice>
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
  const [text, setText] = useState(lang === "fa" ? "وقتی روند تایم چهار ساعته صعودی است و قیمت سقف جلسه آسیا را در تایم ۱۵ دقیقه می‌شکند، خرید کن. حد ضرر زیر آخرین کف، حد سود دو برابر ریسک." : "Buy when the H4 trend is up and price breaks the Asian session high on M15. Stop below the last swing low, target 2R.");
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Card title={L("Describe your rules", "قوانین را توصیف کنید")}>
        <textarea aria-label="Rules in natural language" value={text} onChange={(e) => setText(e.target.value)} rows={9} className={`${inputCls} h-auto py-2 leading-7`} />
        <div className="mt-3 flex gap-2"><FutureButton variant="primary" icon={<Sparkles size={15} />}>{L("Generate structured draft (AI)", "تولید پیش‌نویس ساختاریافته (AI)")}</FutureButton></div>
      </Card>
      <Card title={L("Structured draft", "پیش‌نویس ساختاریافته")} subtitle={L("Editable and validated before use", "قبل از استفاده قابل ویرایش و اعتبارسنجی است")}>
        <Notice tone="teal">{L("No AI provider is configured in Phase 0, so no draft is generated. The output will appear here in this exact schema and must pass validation before it can be saved.", "در فاز صفر ارائه‌دهنده AI پیکربندی نشده و پیش‌نویسی تولید نمی‌شود. خروجی در همین قالب نمایش داده می‌شود و باید پیش از ذخیره اعتبارسنجی شود.")}</Notice>
        <pre dir="ltr" className="mt-3 rounded-[12px] bg-surface-2 p-3 text-[12px] text-fg-2">{`{
  "entry_rules": [ /* … */ ],
  "exit_rules": [ /* … */ ],
  "stop_loss": { /* … */ },
  "take_profit": { /* … */ },
  "validation_status": "UNVALIDATED",
  "execution_mode": "ANALYSIS_ONLY"
}`}</pre>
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
      <PageHeader title={t("builder")} demo={false} subtitle={L("Rule Builder saves real, backtestable strategies. The other tabs are previews.", "سازنده قوانین استراتژی واقعی و قابل بک‌تست ذخیره می‌کند. تب‌های دیگر پیش‌نمایش‌اند.")} />
      <div className="mb-3"><Tabs label="Builder mode" value={tab} onChange={setTab} tabs={[{ value: "rules", label: L("Rule Builder", "سازنده قوانین") }, { value: "visual", label: L("Flow canvas (preview)", "بوم جریان (پیش‌نمایش)") }, { value: "code", label: L("Code Editor", "ویرایشگر کد") }, { value: "nl", label: L("Natural Language", "زبان طبیعی") }]} /></div>
      {tab === "rules" ? <RulesForm /> : tab === "visual" ? <Visual /> : tab === "code" ? <CodeEditor /> : <Natural />}
    </div>
  );
}
