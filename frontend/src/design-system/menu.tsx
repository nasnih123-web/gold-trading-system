import { useEffect, useRef, useState, type ReactNode } from "react";
import { GlassMenu, GlassMenuContent, GlassMenuItem, GlassMenuTrigger, GlassMenuSeparator } from "@glass-hq/liquid-glass";
import { Glass, useGlass } from "./glass";

export interface MenuEntry { label: ReactNode; onSelect?: () => void; icon?: ReactNode; separator?: boolean; disabled?: boolean; active?: boolean }

/** Menu: real GlassMenu (Base UI behaviour, focus restore) when the glass engine is active; accessible fallback otherwise. */
export function Menu({ trigger, items, label, align = "end" }: { trigger: ReactNode; items: MenuEntry[]; label: string; align?: "start" | "end" }) {
  const { engine } = useGlass();
  if (engine === "active") {
    return (
      <GlassMenu>
        <GlassMenuTrigger aria-label={label} className="rounded-[10px]">{trigger}</GlassMenuTrigger>
        <GlassMenuContent align={align} sideOffset={8}>
          {items.map((it, i) => it.separator ? <GlassMenuSeparator key={i} /> : (
            <GlassMenuItem key={i} disabled={it.disabled} onClick={it.onSelect}>
              <span className="flex items-center gap-2">{it.icon}{it.label}{it.active && <span className="ms-auto text-gold">●</span>}</span>
            </GlassMenuItem>
          ))}
        </GlassMenuContent>
      </GlassMenu>
    );
  }
  return <FallbackMenu trigger={trigger} items={items} label={label} align={align} />;
}

function FallbackMenu({ trigger, items, label, align }: { trigger: ReactNode; items: MenuEntry[]; label: string; align: "start" | "end" }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => {
      const els = Array.from(ref.current?.querySelectorAll<HTMLButtonElement>("[role=menuitem]:not([disabled])") ?? []);
      const i = els.indexOf(document.activeElement as HTMLButtonElement);
      if (e.key === "Escape") { setOpen(false); btn.current?.focus(); }
      if (e.key === "ArrowDown") { e.preventDefault(); els[(i + 1) % els.length]?.focus(); }
      if (e.key === "ArrowUp") { e.preventDefault(); els[(i - 1 + els.length) % els.length]?.focus(); }
    };
    document.addEventListener("mousedown", close); document.addEventListener("keydown", key);
    setTimeout(() => ref.current?.querySelector<HTMLButtonElement>("[role=menuitem]")?.focus(), 0);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", key); };
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <button ref={btn} type="button" aria-haspopup="menu" aria-expanded={open} aria-label={label} onClick={() => setOpen((o) => !o)} className="rounded-[10px]">{trigger}</button>
      {open && (
        <div className={`pop-in absolute top-[calc(100%+8px)] z-[90] min-w-[220px] ${align === "end" ? "end-0" : "start-0"}`}>
          <Glass radius={16} className="p-1.5" role="menu" aria-label={label}>
            {items.map((it, i) => it.separator ? <div key={i} className="my-1 h-px bg-[var(--glass-border)]" /> : (
              <button key={i} type="button" role="menuitem" disabled={it.disabled} onClick={() => { it.onSelect?.(); setOpen(false); btn.current?.focus(); }}
                className="flex w-full items-center gap-2 rounded-[10px] px-3 py-2 text-start text-[13px] text-fg-2 hover:bg-surface-2 hover:text-fg focus:bg-surface-2 focus:text-fg focus:outline-none disabled:opacity-40">
                {it.icon}{it.label}{it.active && <span className="ms-auto text-gold">●</span>}
              </button>
            ))}
          </Glass>
        </div>
      )}
    </div>
  );
}
