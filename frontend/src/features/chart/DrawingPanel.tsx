import { Eye, EyeOff, Move, Trash2 } from "lucide-react";
import { useI18n } from "@/i18n";
import { TOOLS, type Drawing, type DrawingKind, type DrawingStyle, type Pt } from "./drawings";

/** Toolbar: pick a drawing tool (click again to cancel). */
export function DrawingToolbar({ tool, pending, onTool }: { tool: DrawingKind | null; pending: number; onTool: (k: DrawingKind | null) => void }) {
  const { L, lang } = useI18n();
  return (
    <div role="toolbar" aria-label={L("Drawing tools", "ابزارهای ترسیم")} className="flex flex-wrap gap-1">
      {(Object.keys(TOOLS) as DrawingKind[]).map((k) => (
        <button key={k} type="button" aria-pressed={tool === k} onClick={() => onTool(tool === k ? null : k)}
          className={`rounded-md border px-2 py-1 text-[11.5px] ${tool === k ? "border-gold bg-[var(--gold-soft,transparent)] text-gold" : "border-line hover:bg-surface-2"}`}>
          {lang === "fa" ? TOOLS[k].fa : TOOLS[k].en}
        </button>
      ))}
      {tool && <span className="self-center text-[11px] text-fg-3" aria-live="polite">{L(`Click the chart: point ${pending + 1} of ${TOOLS[tool].n}`, `روی نمودار کلیک کنید: نقطه ${pending + 1} از ${TOOLS[tool].n}`)}</span>}
    </div>
  );
}

export interface DrawingChange { style?: DrawingStyle; visible?: boolean; text?: string; points?: Pt[] }

/** List of the chart's drawings with edit controls. All changes go through onChange / onDelete (persisted by the caller). */
export function DrawingPanel({ drawings, moving, onChange, onDelete, onMove }: { drawings: Drawing[]; moving: string | null;
  onChange: (d: Drawing, ch: DrawingChange) => void; onDelete: (d: Drawing) => void; onMove: (d: Drawing | null) => void }) {
  const { L, lang } = useI18n();
  if (!drawings.length) return <p className="text-[12px] text-fg-3">{L("No drawings on this symbol and timeframe.", "ترسیمی برای این نماد و تایم‌فریم نیست.")}</p>;
  return (
    <ul className="grid gap-2" aria-label={L("Drawings", "ترسیم‌ها")}>
      {drawings.map((d) => (
        <li key={d.id} className="rounded-lg border border-line p-2 text-[12px]" data-testid={`drawing-${d.id}`}>
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: d.style.color }} />
            <span className="flex-1 truncate font-semibold">{lang === "fa" ? TOOLS[d.kind].fa : TOOLS[d.kind].en}</span>
            <button type="button" aria-label={d.visible ? L("Hide", "پنهان") : L("Show", "نمایش")} onClick={() => onChange(d, { visible: !d.visible })} className="rounded p-1 hover:bg-surface-2">{d.visible ? <Eye size={13} /> : <EyeOff size={13} />}</button>
            <button type="button" aria-label={L("Move", "جابه‌جایی")} aria-pressed={moving === d.id} onClick={() => onMove(moving === d.id ? null : d)} className={`rounded p-1 hover:bg-surface-2 ${moving === d.id ? "text-gold" : ""}`}><Move size={13} /></button>
            <button type="button" aria-label={L("Delete", "حذف")} onClick={() => onDelete(d)} className="rounded p-1 text-neg hover:bg-surface-2"><Trash2 size={13} /></button>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <input type="color" aria-label={L("Colour", "رنگ")} value={d.style.color} onChange={(e) => onChange(d, { style: { ...d.style, color: e.target.value } })} className="h-6 w-8 cursor-pointer bg-transparent" />
            <select aria-label={L("Width", "ضخامت")} value={d.style.width} onChange={(e) => onChange(d, { style: { ...d.style, width: Number(e.target.value) } })} className="h-6 rounded border border-line bg-surface-2 px-1">
              {[1, 2, 3, 4, 6, 8].map((w) => <option key={w} value={w}>{w}px</option>)}
            </select>
            <select aria-label={L("Line style", "سبک خط")} value={d.style.dash} onChange={(e) => onChange(d, { style: { ...d.style, dash: e.target.value as DrawingStyle["dash"] } })} className="h-6 rounded border border-line bg-surface-2 px-1">
              <option value="solid">—</option><option value="dashed">- -</option><option value="dotted">···</option>
            </select>
          </div>
          {(d.kind === "text" || d.kind === "horizontal_line" || d.kind === "sr_zone" || d.kind === "vertical_line") && (
            <input aria-label={L("Label text", "متن برچسب")} defaultValue={d.text ?? ""} maxLength={500} onBlur={(e) => { if (e.target.value !== (d.text ?? "")) onChange(d, { text: e.target.value }); }}
              className="mt-1.5 h-6 w-full rounded border border-line bg-surface-2 px-1" />
          )}
          <div className="mt-1.5 grid gap-1" dir="ltr">
            {d.points.map((q, i) => q.p != null && (
              <label key={i} className="flex items-center gap-1 text-[11px] text-fg-3">P{i + 1}
                <input type="number" step="any" aria-label={`${L("Price", "قیمت")} ${i + 1}`} defaultValue={q.p} key={`${d.revision}-${i}`}
                  onBlur={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && v !== q.p) onChange(d, { points: d.points.map((x, j) => (j === i ? { ...x, p: v } : x)) }); }}
                  className="h-6 w-full rounded border border-line bg-surface-2 px-1 text-fg" />
              </label>
            ))}
          </div>
        </li>
      ))}
    </ul>
  );
}
