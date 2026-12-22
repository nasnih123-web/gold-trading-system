import { useMemo, useRef, useState } from "react";
import { CheckCircle2, FolderOpen, Hammer, Plus, Save, Send, Trash2, XCircle } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, Notice, inputCls } from "@/design-system/ui";
import { apiGet, apiPost } from "@/services/api";
import { addNode, canConnect, connect, DEF, NODE_DEFS, removeNode, sampleGraph, setParam, type CompileResult, type Graph } from "./graph";

interface SavedGraph { graph_key: string; version: number; name: string; compile_status: string; created_at: string; graph?: Graph }
const W = 178;
const nodeH = (type: string) => Math.max(44, 18 + (DEF[type]?.inputs.length ?? 0) * 18);
const inY = (i: number) => 18 + i * 18;

/** Node-graph strategy editor. Edits locally with typed-port / cycle checks, compiles and versions on the backend. */
export default function FlowCanvas({ initial }: { initial?: Graph }) {
  const { L, lang } = useI18n();
  const [g, setG] = useState<Graph>(initial ?? sampleGraph());
  const [sel, setSel] = useState<string | null>(null);
  const [link, setLink] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [result, setResult] = useState<CompileResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("Flow strategy");
  const [saved, setSaved] = useState<{ key: string; version: number } | null>(null);
  const [library, setLibrary] = useState<SavedGraph[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const counter = useRef(1);
  const drag = useRef<{ id: string; dx: number; dy: number } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const bad = useMemo(() => new Set((result?.errors ?? []).map((e) => e.node_id).filter(Boolean) as string[]), [result]);
  const edit = (ng: Graph) => { setG(ng); setResult(null); };
  const label = (type: string) => (lang === "fa" ? DEF[type]?.fa : DEF[type]?.en) ?? type;

  const add = (type: string) => {
    let id = `${type}_${counter.current++}`;
    while (g.nodes.some((n) => n.id === id)) id = `${type}_${counter.current++}`;
    edit(addNode(g, type, id, { x: 30 + (g.nodes.length % 5) * 36, y: 300 + (g.nodes.length % 4) * 22 }));
    setSel(id);
  };
  const tryConnect = (to: string, port: string) => {
    if (!link) return;
    const r = canConnect(g, link, to, port);
    if (r.ok) { edit(connect(g, link, to, port)); setProblem(null); } else setProblem(r.reason);
    setLink(null);
  };
  const call = async <T,>(fn: () => Promise<T>) => { setBusy(true); setMsg(null); try { return await fn(); } catch (e) { setMsg((e as Error).message); return null; } finally { setBusy(false); } };
  const compile = () => call(async () => setResult(await apiPost<CompileResult>("/strategy-builder/graphs/compile", { graph: g })));
  const save = () => call(async () => {
    const r = await apiPost<{ graph_key: string; version: number; compile: CompileResult }>("/strategy-builder/graphs", { name, graph: g, graph_key: saved?.key ?? null });
    setSaved({ key: r.graph_key, version: r.version }); setResult(r.compile);
    setMsg(L(`Saved as version ${r.version}`, `به‌عنوان نسخه ${r.version} ذخیره شد`));
  });
  const publish = () => call(async () => {
    if (!saved) return;
    const r = await apiPost<{ strategy_id: string; version: number }>(`/strategy-builder/graphs/${saved.key}/versions/${saved.version}/publish`, { name });
    setMsg(L(`Published as strategy version ${r.version} (DRAFT, analysis only)`, `به‌عنوان نسخه ${r.version} استراتژی منتشر شد (پیش‌نویس، فقط تحلیل)`));
  });
  const openLibrary = () => call(async () => setLibrary(await apiGet<SavedGraph[]>("/strategy-builder/graphs")));
  const load = (s: SavedGraph) => call(async () => {
    const v = await apiGet<SavedGraph>(`/strategy-builder/graphs/${s.graph_key}/versions/${s.version}`);
    if (v.graph) { setG(v.graph); setSaved({ key: s.graph_key, version: s.version }); setName(s.name); setResult(null); setLibrary(null); }
  });
  const node = g.nodes.find((n) => n.id === sel);

  return (
    <div className="grid gap-3 lg:grid-cols-[210px_1fr_290px]">
      <Card title={L("Node library", "کتابخانه گره‌ها")} bodyClass="p-2">
        {NODE_DEFS.map((d) => (
          <button key={d.type} type="button" onClick={() => add(d.type)} aria-label={`${L("Add", "افزودن")} ${d.en}`} className="mb-1 flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-start text-[12.5px] hover:bg-surface-2">
            <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: d.color }} /><span className="truncate">{label(d.type)}</span><Plus size={13} className="ms-auto text-fg-3" />
          </button>
        ))}
      </Card>
      <div ref={box} dir="ltr" data-testid="flow-canvas" className="panel relative h-[520px] overflow-auto" style={{ backgroundImage: "radial-gradient(var(--border) 1px, transparent 1px)", backgroundSize: "18px 18px" }}
        onPointerMove={(e) => { if (!drag.current || !box.current) return; const r = box.current.getBoundingClientRect(); const d = drag.current;
          setG((x) => ({ ...x, nodes: x.nodes.map((n) => (n.id === d.id ? { ...n, position: { x: Math.max(0, e.clientX - r.left - d.dx), y: Math.max(0, e.clientY - r.top - d.dy) } } : n)) })); }}
        onPointerUp={() => { drag.current = null; }}>
        <svg className="pointer-events-none absolute inset-0 h-[1200px] w-[1600px]">
          {g.edges.map((e, i) => { const a = g.nodes.find((n) => n.id === e.source), b = g.nodes.find((n) => n.id === e.target); if (!a || !b) return null;
            const pi = Math.max(0, DEF[b.type]?.inputs.findIndex((p) => p.port === e.target_port) ?? 0);
            const x1 = a.position.x + W, y1 = a.position.y + nodeH(a.type) / 2, x2 = b.position.x, y2 = b.position.y + inY(pi);
            return <path key={i} d={`M${x1},${y1} C${x1 + 60},${y1} ${x2 - 60},${y2} ${x2},${y2}`} stroke="var(--border-strong)" strokeWidth="2" fill="none" />; })}
        </svg>
        {g.nodes.map((n) => { const d = DEF[n.type]; return (
          <div key={n.id} role="button" tabIndex={0} aria-label={`Node ${n.id}`} aria-pressed={sel === n.id} data-error={bad.has(n.id) || undefined}
            onPointerDown={(e) => { try { (e.target as HTMLElement).setPointerCapture?.(e.pointerId); } catch { /* no active pointer (synthetic event) */ } drag.current = { id: n.id, dx: e.nativeEvent.offsetX, dy: e.nativeEvent.offsetY }; setSel(n.id); }}
            onKeyDown={(e) => { if (e.key === "Delete") { edit(removeNode(g, n.id)); setSel(null); } }}
            className={`absolute cursor-grab select-none rounded-[12px] border bg-surface-2 px-3 py-1 text-[12px] shadow-md ${bad.has(n.id) ? "border-neg" : sel === n.id ? "border-gold" : "border-line"}`}
            style={{ left: n.position.x, top: n.position.y, width: W, height: nodeH(n.type) }}>
            <div className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: d?.color ?? "var(--neg)" }} /><span className="truncate font-semibold">{label(n.type)}</span></div>
            <div className="truncate text-[10.5px] text-fg-3">{Object.values(n.params).join(" · ")}</div>
            {d?.inputs.map((p, i) => (
              <button key={p.port} type="button" aria-label={`Input ${p.port} of ${n.id}`} title={p.port} onPointerDown={(e) => e.stopPropagation()} onClick={() => tryConnect(n.id, p.port)}
                className="absolute -start-2 h-3.5 w-3.5 rounded-full border-2 border-line-strong bg-surface" style={{ top: inY(i) - 7 }} />
            ))}
            {d?.output && <button type="button" aria-label={`Output of ${n.id}`} onPointerDown={(e) => e.stopPropagation()} onClick={() => setLink(link === n.id ? null : n.id)}
              className={`absolute -end-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 rounded-full border-2 ${link === n.id ? "border-gold bg-gold" : "border-line-strong bg-surface"}`} />}
          </div>); })}
        <div className="pointer-events-none absolute bottom-2 start-2 text-[11px] text-fg-3">{L("Drag to move · click an output ●, then an input ● · Delete removes the selected node", "برای جابه‌جایی بکشید · ابتدا خروجی ● و سپس ورودی ● را کلیک کنید · Delete گره انتخاب‌شده را حذف می‌کند")}</div>
      </div>
      <div className="grid content-start gap-3">
        {problem && <div role="alert"><Notice tone="warn">{problem}</Notice></div>}
        <Card title={node ? `${label(node.type)} · ${node.id}` : L("Node settings", "تنظیمات گره")}>
          {!node ? <p className="text-[12px] text-fg-3">{L("Select a node to edit its parameters.", "برای ویرایش پارامترها یک گره انتخاب کنید.")}</p> : <div className="grid gap-2">
            {DEF[node.type]?.fields.map((f) => (
              <label key={f.key} className="grid gap-1 text-[12px]"><span className="text-fg-3">{f.key}</span>
                {f.kind === "select" ? <select aria-label={f.key} value={String(node.params[f.key] ?? "")} onChange={(e) => edit(setParam(g, node.id, f.key, e.target.value))} className={inputCls}>{f.options!.map((o) => <option key={o}>{o}</option>)}</select>
                  : <input aria-label={f.key} type="number" min={f.min} max={f.max} step={f.step} value={node.params[f.key] ?? ""} onChange={(e) => edit(setParam(g, node.id, f.key, e.target.value === "" ? null : Number(e.target.value)))} className={inputCls} />}
              </label>
            ))}
            {g.edges.filter((e) => e.target === node.id).map((e) => (
              <div key={`${e.source}-${e.target_port}`} className="flex items-center justify-between text-[11.5px] text-fg-3" dir="ltr"><span>{e.source} → {e.target_port}</span>
                <button type="button" aria-label={`Disconnect ${e.source}`} onClick={() => edit({ ...g, edges: g.edges.filter((x) => x !== e) })} className="text-neg">×</button></div>
            ))}
            <Button size="sm" icon={<Trash2 size={13} />} onClick={() => { edit(removeNode(g, node.id)); setSel(null); }}>{L("Delete node", "حذف گره")}</Button>
          </div>}
        </Card>
        <Card title={L("Compile", "کامپایل")}>
          <input aria-label={L("Graph name", "نام گراف")} className={inputCls} value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
          <div className="mt-2 grid grid-cols-2 gap-2">
            <Button variant="primary" icon={<Hammer size={14} />} disabledReason={busy ? "…" : undefined} onClick={compile}>{L("Compile", "کامپایل")}</Button>
            <Button icon={<Save size={14} />} disabledReason={busy ? "…" : undefined} onClick={save}>{L("Save version", "ذخیره نسخه")}</Button>
            <Button icon={<FolderOpen size={14} />} onClick={openLibrary}>{L("Open…", "باز کردن…")}</Button>
            <Button icon={<Send size={14} />} disabledReason={!saved ? L("Save a version first", "ابتدا نسخه را ذخیره کنید") : result && !result.ok ? L("Fix compile errors", "خطاهای کامپایل را رفع کنید") : undefined} onClick={publish}>{L("Publish", "انتشار")}</Button>
          </div>
          {saved && <div className="mt-2"><Badge>{L("version", "نسخه")} {saved.version}</Badge></div>}
          {msg && <p className="mt-2 text-[12px]" role="status">{msg}</p>}
          {result && <div className="mt-3 grid gap-1.5" data-testid="compile-result">
            {result.ok ? <div className="flex items-center gap-2 text-[13px] text-pos"><CheckCircle2 size={16} />{L("Compiled", "کامپایل شد")} · {result.compiler_version}</div>
              : <div className="flex items-center gap-2 text-[13px] text-neg"><XCircle size={16} />{L(`${result.errors.length} error(s)`, `${result.errors.length} خطا`)}</div>}
            <ul className="grid gap-1" dir="ltr">
              {result.errors.map((e, i) => <li key={i} className="text-[11.5px] text-neg"><b>{e.code}</b>{e.node_id ? ` [${e.node_id}]` : ""}: {e.message}</li>)}
              {result.warnings.map((e, i) => <li key={`w${i}`} className="text-[11.5px] text-warn"><b>{e.code}</b>{e.node_id ? ` [${e.node_id}]` : ""}: {e.message}</li>)}
            </ul>
            {result.ok && <pre dir="ltr" className="max-h-48 overflow-auto rounded-[10px] bg-surface-2 p-2 text-[11px]">{JSON.stringify(result.definition, null, 1)}</pre>}
          </div>}
          {library && <div className="mt-3 grid gap-1">{library.length ? library.map((s) => (
            <button key={s.graph_key} type="button" onClick={() => load(s)} className="rounded-lg px-2 py-1 text-start text-[12px] hover:bg-surface-2">{s.name} · v{s.version} · {s.compile_status}</button>
          )) : <p className="text-[12px] text-fg-3">{L("No saved graphs.", "گرافی ذخیره نشده است.")}</p>}</div>}
          <p className="mt-2 text-[11px] text-fg-3">{L("Compiled on the backend into the same rule schema as the Rule Builder. Nothing is executed; published versions are DRAFT / analysis only.", "در Backend به همان قالب قوانین سازنده قوانین تبدیل می‌شود. چیزی اجرا نمی‌شود؛ نسخه‌های منتشرشده پیش‌نویس و فقط تحلیلی‌اند.")}</p>
        </Card>
      </div>
    </div>
  );
}
