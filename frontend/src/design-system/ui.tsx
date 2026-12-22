import { useEffect, useId, useMemo, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { AlertTriangle, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, CloudOff, Inbox, Info, Loader2, Lock, PlugZap, Timer, X } from "lucide-react";
import { useI18n } from "@/i18n";
import { Glass } from "./glass";
import { toast } from "./toast";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "buy" | "sell";
const variants: Record<Variant, string> = {
  primary: "bg-gold text-[#0B1017] hover:brightness-110",
  secondary: "bg-surface-2 text-fg border border-line hover:border-line-strong hover:bg-surface-3",
  ghost: "text-fg-2 hover:text-fg hover:bg-surface-2",
  danger: "bg-neg/15 text-neg border border-neg/30 hover:bg-neg/25",
  buy: "bg-pos text-white hover:brightness-110",
  sell: "bg-neg text-white hover:brightness-110",
};

export function Button({ variant = "secondary", size = "md", icon, children, className = "", disabledReason, ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: "sm" | "md" | "lg"; icon?: ReactNode; disabledReason?: string }) {
  const sz = size === "sm" ? "h-8 px-3 text-[12.5px]" : size === "lg" ? "h-11 px-5 text-[15px]" : "h-9 px-4 text-[13.5px]";
  const disabled = p.disabled || !!disabledReason;
  return (
    <button
      type="button"
      {...p}
      disabled={disabled}
      title={disabledReason ?? p.title}
      aria-disabled={disabled || undefined}
      className={`inline-flex items-center justify-center gap-2 rounded-[10px] font-medium transition-all duration-150 active:scale-[.97] disabled:cursor-not-allowed disabled:opacity-45 disabled:active:scale-100 ${sz} ${variants[variant]} ${className}`}
    >
      {icon}
      {children}
    </button>
  );
}

/** A control for a capability that does not exist yet: it always explains itself. */
export function FutureButton({ children, icon, variant = "secondary", size = "md", className = "" }:
  { children: ReactNode; icon?: ReactNode; variant?: Variant; size?: "sm" | "md" | "lg"; className?: string }) {
  const { t, L } = useI18n();
  return (
    <Button variant={variant} size={size} icon={icon} className={className}
      onClick={() => toast({ kind: "info", title: t("phaseNext"), body: L("This action is not implemented in v1.0 and has no effect. See ROADMAP.md.", "این عملیات در نسخه ۱.۰ پیاده‌سازی نشده و اثری ندارد. ROADMAP.md را ببینید.") })}>
      {children}
    </Button>
  );
}

export function Badge({ tone = "neutral", children, className = "" }: { tone?: "neutral" | "gold" | "teal" | "pos" | "neg" | "warn"; children: ReactNode; className?: string }) {
  const tones = {
    neutral: "bg-surface-3 text-fg-2", gold: "bg-[var(--gold-soft)] text-gold", teal: "bg-[var(--teal-soft)] text-teal",
    pos: "bg-[var(--pos-soft)] text-pos", neg: "bg-[var(--neg-soft)] text-neg", warn: "bg-[var(--warn-soft)] text-warn",
  };
  return <span className={`inline-flex items-center gap-1 rounded-md px-2 py-[2px] text-[11px] font-semibold tracking-wide whitespace-nowrap ${tones[tone]} ${className}`}>{children}</span>;
}

export function DemoBadge({ className = "" }: { className?: string }) {
  const { t } = useI18n();
  return <Badge tone="warn" className={className}><span aria-hidden>●</span>{t("demo")}<span className="sr-only">{t("demoData")}</span></Badge>;
}

export function Card({ title, subtitle, actions, children, className = "", demo, bodyClass = "p-4", id }:
  { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; demo?: boolean; bodyClass?: string; id?: string }) {
  return (
    <section className={`panel flex min-w-0 flex-col ${className}`} aria-labelledby={id}>
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div className="min-w-0">
            <h2 id={id} className="flex items-center gap-2 truncate text-[14px] font-semibold text-fg">{title}{demo && <DemoBadge />}</h2>
            {subtitle && <p className="truncate text-[12px] text-fg-3">{subtitle}</p>}
          </div>
          <div className="flex shrink-0 items-center gap-2">{actions}</div>
        </header>
      )}
      <div className={`min-h-0 flex-1 ${bodyClass}`}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, delta, tone, hint }: { label: string; value: string; delta?: string; tone?: "pos" | "neg"; hint?: string }) {
  return (
    <div className="panel relative overflow-hidden p-4" title={hint}>
      <div className="text-[12px] text-fg-3">{label}</div>
      <div className="num mt-1 text-[20px] font-semibold text-fg" style={{ textAlign: "start" }}>{value}</div>
      {delta && <div className={`num mt-1 text-[12px] ${tone === "pos" ? "pos" : tone === "neg" ? "neg" : "text-fg-3"}`} style={{ textAlign: "start" }}>{delta}</div>}
      <div className="pointer-events-none absolute -end-6 -top-6 h-20 w-20 rounded-full opacity-60" style={{ background: "radial-gradient(closest-side, var(--gold-soft), transparent)" }} />
    </div>
  );
}

export function Segmented<T extends string>({ value, onChange, options, label, size = "md" }:
  { value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; label: string; size?: "sm" | "md" }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-[10px] border border-line bg-surface-2 p-[3px]">
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={value === o.value} type="button" onClick={() => onChange(o.value)}
          className={`rounded-[8px] px-3 ${size === "sm" ? "h-7 text-[12px]" : "h-8 text-[13px]"} font-medium transition-colors ${value === o.value ? "bg-surface text-fg shadow-sm ring-1 ring-line-strong" : "text-fg-3 hover:text-fg"}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Tabs({ tabs, value, onChange, label }: { tabs: { value: string; label: string; badge?: ReactNode }[]; value: string; onChange: (v: string) => void; label: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: React.KeyboardEvent, i: number) => {
    const dir = document.documentElement.dir === "rtl" ? -1 : 1;
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    let n = e.key === "ArrowRight" ? i + dir : i - dir;
    n = (n + tabs.length) % tabs.length;
    refs.current[n]?.focus(); onChange(tabs[n].value);
  };
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((tb, i) => (
        <button key={tb.value} ref={(el) => { refs.current[i] = el; }} role="tab" aria-selected={value === tb.value} tabIndex={value === tb.value ? 0 : -1}
          onKeyDown={(e) => onKey(e, i)} onClick={() => onChange(tb.value)}
          className={`relative -mb-px flex items-center gap-2 whitespace-nowrap px-3 py-2.5 text-[13px] font-medium transition-colors ${value === tb.value ? "text-fg" : "text-fg-3 hover:text-fg-2"}`}>
          {tb.label}{tb.badge}
          <span className={`absolute inset-x-2 bottom-0 h-[2px] rounded-full transition-all ${value === tb.value ? "bg-gold" : "bg-transparent"}`} />
        </button>
      ))}
    </div>
  );
}

export interface Column<T> { key: string; header: string; render: (r: T) => ReactNode; sort?: (r: T) => number | string; num?: boolean; width?: string }

export function DataTable<T>({ rows, columns, pageSize = 8, caption, empty, rowKey, dense }:
  { rows: T[]; columns: Column<T>[]; pageSize?: number; caption: string; empty?: ReactNode; rowKey: (r: T) => string; dense?: boolean }) {
  const { L } = useI18n();
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(null);
  const [page, setPage] = useState(0);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    if (!col?.sort) return rows;
    return [...rows].sort((a, b) => { const x = col.sort!(a), y = col.sort!(b); return (x < y ? -1 : x > y ? 1 : 0) * sort.dir; });
  }, [rows, sort, columns]);
  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const p = Math.min(page, pages - 1);
  const view = sorted.slice(p * pageSize, p * pageSize + pageSize);
  if (!rows.length) return <>{empty ?? <StateView kind="empty" />}</>;
  return (
    <div className="flex flex-col">
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-[13px]">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b border-line text-fg-3">
              {columns.map((c) => (
                <th key={c.key} scope="col" style={{ width: c.width }} className={`whitespace-nowrap px-3 py-2 text-start text-[11.5px] font-semibold uppercase tracking-wide`}
                  aria-sort={sort?.key === c.key ? (sort.dir === 1 ? "ascending" : "descending") : undefined}>
                  {c.sort ? (
                    <button type="button" className="inline-flex items-center gap-1 hover:text-fg" onClick={() => setSort((s) => ({ key: c.key, dir: s?.key === c.key && s.dir === 1 ? -1 : 1 }))}>
                      {c.header}
                      {sort?.key === c.key ? (sort.dir === 1 ? <ChevronUp size={13} /> : <ChevronDown size={13} />) : <ChevronDown size={13} className="opacity-30" />}
                    </button>
                  ) : c.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {view.map((r) => (
              <tr key={rowKey(r)} className="border-b border-line/60 transition-colors last:border-0 hover:bg-surface-2">
                {columns.map((c) => <td key={c.key} className={`whitespace-nowrap px-3 ${dense ? "py-1.5" : "py-2.5"} ${c.num ? "num text-end" : "text-fg"}`}>{c.render(r)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <nav aria-label={L("Pagination", "صفحه‌بندی")} className="flex items-center justify-between border-t border-line px-3 py-2 text-[12px] text-fg-3">
          <span className="num">{p * pageSize + 1}–{Math.min(sorted.length, (p + 1) * pageSize)} / {sorted.length}</span>
          <div className="flex items-center gap-1">
            <Button size="sm" variant="ghost" aria-label={L("Previous page", "صفحه قبل")} disabled={p === 0} onClick={() => setPage(p - 1)}><ChevronLeft size={14} className="rtl:rotate-180" /></Button>
            <span className="num px-2">{p + 1} / {pages}</span>
            <Button size="sm" variant="ghost" aria-label={L("Next page", "صفحه بعد")} disabled={p >= pages - 1} onClick={() => setPage(p + 1)}><ChevronRight size={14} className="rtl:rotate-180" /></Button>
          </div>
        </nav>
      )}
    </div>
  );
}

export type StateKind = "loading" | "empty" | "error" | "disconnected" | "stale" | "offline" | "locked" | "future";
export function StateView({ kind, title, body, action }: { kind: StateKind; title?: string; body?: string; action?: ReactNode }) {
  const { L, t } = useI18n();
  const cfg: Record<StateKind, { icon: ReactNode; title: string; body: string; tone: string }> = {
    loading: { icon: <Loader2 className="animate-spin" />, title: L("Loading…", "در حال بارگذاری…"), body: "", tone: "text-fg-3" },
    empty: { icon: <Inbox />, title: t("noData"), body: L("Nothing to show for the current filters.", "برای فیلترهای فعلی موردی وجود ندارد."), tone: "text-fg-3" },
    error: { icon: <AlertTriangle />, title: L("Something went wrong", "خطایی رخ داد"), body: L("The request failed. Details are in System Health.", "درخواست ناموفق بود. جزئیات در سلامت سامانه است."), tone: "text-neg" },
    disconnected: { icon: <PlugZap />, title: t("disconnected"), body: L("The source is not connected.", "منبع متصل نیست."), tone: "text-warn" },
    stale: { icon: <Timer />, title: L("Stale data", "داده قدیمی"), body: L("Last update is older than the freshness threshold.", "آخرین به‌روزرسانی از آستانه تازگی قدیمی‌تر است."), tone: "text-warn" },
    offline: { icon: <CloudOff />, title: L("Offline", "آفلاین"), body: L("No network connection.", "اتصال شبکه برقرار نیست."), tone: "text-warn" },
    locked: { icon: <Lock />, title: t("tradingLocked"), body: L("Order execution does not exist in this build.", "اجرای سفارش در این نسخه وجود ندارد."), tone: "text-warn" },
    future: { icon: <Info />, title: t("phaseNext"), body: "", tone: "text-teal" },
  };
  const c = cfg[kind];
  return (
    <div role={kind === "error" ? "alert" : "status"} className="flex flex-col items-center justify-center gap-2 px-6 py-10 text-center">
      <div className={`flex h-11 w-11 items-center justify-center rounded-full bg-surface-2 ${c.tone}`}>{c.icon}</div>
      <div className="text-[14px] font-semibold text-fg">{title ?? c.title}</div>
      {(body ?? c.body) && <p className="max-w-sm text-[12.5px] text-fg-3">{body ?? c.body}</p>}
      {action}
    </div>
  );
}

export function Notice({ tone = "teal", children, icon }: { tone?: "teal" | "warn" | "neg" | "gold"; children: ReactNode; icon?: ReactNode }) {
  const map = { teal: "border-teal/30 bg-[var(--teal-soft)] text-teal", warn: "border-warn/30 bg-[var(--warn-soft)] text-warn", neg: "border-neg/30 bg-[var(--neg-soft)] text-neg", gold: "border-gold/30 bg-[var(--gold-soft)] text-gold" };
  return <div className={`flex items-start gap-2 rounded-[12px] border px-3 py-2.5 text-[12.5px] ${map[tone]}`}>{icon ?? <Info size={16} className="mt-[2px] shrink-0" />}<div className="text-fg-2">{children}</div></div>;
}

export function Field({ label, children, hint }: { label: string; children: (id: string) => ReactNode; hint?: string }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[12px] font-medium text-fg-2">{label}</label>
      {children(id)}
      {hint && <span className="text-[11.5px] text-fg-3">{hint}</span>}
    </div>
  );
}
export const inputCls = "h-9 w-full rounded-[10px] border border-line bg-surface-2 px-3 text-[13.5px] text-fg placeholder:text-fg-3 transition-colors focus:border-gold focus:outline-none disabled:opacity-50";

export function Switch({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} disabled={disabled} onClick={() => onChange(!checked)}
      className={`relative h-6 w-11 shrink-0 rounded-full transition-colors disabled:opacity-40 ${checked ? "bg-gold" : "bg-surface-3 ring-1 ring-line-strong"}`}>
      <span className={`absolute top-[3px] h-[18px] w-[18px] rounded-full bg-white shadow transition-all ${checked ? "start-[23px]" : "start-[3px]"}`} />
    </button>
  );
}

export function Modal({ open, onClose, title, children, footer, width = 520 }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; width?: number }) {
  const { t } = useI18n();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const el = ref.current;
    el?.querySelector<HTMLElement>("button, input, select, textarea, [tabindex]")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && el) {
        const f = el.querySelectorAll<HTMLElement>("button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex='-1'])");
        if (!f.length) return;
        const first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("keydown", onKey); prev?.focus(); };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/45 backdrop-blur-[2px]" onClick={onClose} aria-hidden />
      <div ref={ref} role="dialog" aria-modal="true" aria-label={title} className="pop-in relative w-full" style={{ maxWidth: width }}>
        <Glass radius={22} className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--glass-border)] px-5 py-3.5">
            <h2 className="text-[15px] font-semibold">{title}</h2>
            <button type="button" aria-label={t("close")} onClick={onClose} className="rounded-lg p-1.5 text-fg-3 hover:bg-surface-2 hover:text-fg"><X size={16} /></button>
          </div>
          <div className="max-h-[70vh] overflow-y-auto px-5 py-4">{children}</div>
          {footer && <div className="flex justify-end gap-2 border-t border-[var(--glass-border)] px-5 py-3">{footer}</div>}
        </Glass>
      </div>
    </div>
  );
}

export function PageHeader({ title, subtitle, actions, demo = true }: { title: string; subtitle?: string; actions?: ReactNode; demo?: boolean }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="flex items-center gap-2 text-[22px] font-bold tracking-tight">{title}{demo && <DemoBadge />}</h1>
        {subtitle && <p className="mt-0.5 text-[13px] text-fg-3">{subtitle}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{actions}</div>
    </div>
  );
}

export function Delta({ v, pct }: { v: number; pct?: boolean }) {
  const { fmtNum, fmtPct } = useI18n();
  return <span className={`num ${v > 0 ? "pos" : v < 0 ? "neg" : "text-fg-3"}`}>{pct ? fmtPct(v) : `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmtNum(Math.abs(v))}`}</span>;
}
