import { useEffect, useState } from "react";
import { CheckCircle2, Info, TriangleAlert, X } from "lucide-react";
import { Glass } from "./glass";

export interface ToastMsg { id: number; kind: "info" | "success" | "warn"; title: string; body?: string }
type Listener = (t: ToastMsg) => void;
const listeners = new Set<Listener>();
let seq = 0;
export function toast(t: Omit<ToastMsg, "id">) { const m = { ...t, id: ++seq }; listeners.forEach((l) => l(m)); }

export function Toaster() {
  const [items, setItems] = useState<ToastMsg[]>([]);
  useEffect(() => {
    const l: Listener = (t) => {
      setItems((s) => [...s.slice(-3), t]);
      setTimeout(() => setItems((s) => s.filter((x) => x.id !== t.id)), 4200);
    };
    listeners.add(l);
    return () => { listeners.delete(l); };
  }, []);
  return (
    <div aria-live="polite" className="pointer-events-none fixed bottom-12 end-4 z-[120] flex w-[340px] max-w-[calc(100vw-2rem)] flex-col gap-2">
      {items.map((t) => (
        <div key={t.id} className="pop-in pointer-events-auto">
          <Glass radius={16} className="flex items-start gap-3 p-3.5">
            <span className={t.kind === "success" ? "text-pos" : t.kind === "warn" ? "text-warn" : "text-teal"}>
              {t.kind === "success" ? <CheckCircle2 size={18} /> : t.kind === "warn" ? <TriangleAlert size={18} /> : <Info size={18} />}
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-[13px] font-semibold">{t.title}</div>
              {t.body && <div className="mt-0.5 text-[12px] text-fg-2">{t.body}</div>}
            </div>
            <button type="button" aria-label="Dismiss" className="text-fg-3 hover:text-fg" onClick={() => setItems((s) => s.filter((x) => x.id !== t.id))}><X size={14} /></button>
          </Glass>
        </div>
      ))}
    </div>
  );
}
