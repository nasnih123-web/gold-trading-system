import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CornerDownLeft, Search } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { NAV } from "@/app/nav";
import { Glass } from "@/design-system/glass";
import { useApi } from "@/hooks/useApi";
import { useAccounts } from "@/features/common";
import type { StrategyRow } from "@/services/api";

interface Inst { symbol: string; name: string; name_fa: string }

interface Cmd { id: string; label: string; group: string; run: () => void }

/** Ctrl+K palette. Navigation and UI preferences only — trading actions are deliberately absent. */
export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, L, lang } = useI18n();
  const { prefs, set } = usePrefs();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const accs = useAccounts(0);
  const instR = useApi<Inst[]>(open && accs.online ? "/market/instruments" : null);
  const stratR = useApi<StrategyRow[]>(open && accs.online ? "/strategies" : null);
  const instruments = useMemo(() => instR.data ?? [], [instR.data]), strategies = useMemo(() => stratR.data ?? [], [stratR.data]), accounts = accs.list;
  const cmds = useMemo<Cmd[]>(() => [
    ...NAV.map((n) => ({ id: n.path, label: t(n.key), group: L("Pages", "صفحات"), run: () => nav(n.path) })),
    ...instruments.map((i) => ({ id: i.symbol, label: `${i.symbol} — ${lang === "fa" ? i.name_fa : i.name}`, group: L("Instruments", "دارایی‌ها"), run: () => nav(`/chart?symbol=${i.symbol}`) })),
    ...strategies.map((s) => ({ id: s.id, label: s.name, group: L("Strategies", "استراتژی‌ها"), run: () => nav("/strategies") })),
    ...accounts.map((a) => ({ id: a.id, label: a.alias, group: L("Accounts", "حساب‌ها"), run: () => set("accountId", a.id) })),
    { id: "theme", label: L("Toggle dark / light theme", "تغییر تم تاریک / روشن"), group: L("Commands", "دستورات"), run: () => set("theme", prefs.theme === "dark" ? "light" : "dark") },
    { id: "lang", label: L("Switch to Persian", "Switch to English"), group: L("Commands", "دستورات"), run: () => set("lang", prefs.lang === "fa" ? "en" : "fa") },
    { id: "side", label: L("Toggle sidebar", "باز/بسته کردن منو"), group: L("Commands", "دستورات"), run: () => set("sidebarCollapsed", !prefs.sidebarCollapsed) },
  ], [t, L, lang, nav, set, prefs, instruments, strategies, accounts]);
  const list = useMemo(() => cmds.filter((c) => c.label.toLowerCase().includes(q.toLowerCase())).slice(0, 12), [cmds, q]);
  useEffect(() => { if (open) { setQ(""); setIdx(0); setTimeout(() => input.current?.focus(), 0); } }, [open]);
  useEffect(() => setIdx(0), [q]);
  if (!open) return null;
  const run = (c?: Cmd) => { if (c) { c.run(); onClose(); } };
  return (
    <div className="fixed inset-0 z-[110] flex items-start justify-center px-4 pt-[12vh]" role="dialog" aria-modal="true" aria-label={L("Command palette", "جست‌وجوی سراسری")}>
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden />
      <div className="pop-in relative w-full max-w-[600px]">
        <Glass radius={22} className="overflow-hidden">
          <div className="flex items-center gap-3 border-b border-[var(--glass-border)] px-4">
            <Search size={17} className="text-fg-3" />
            <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} placeholder={L("Search pages, instruments, strategies, commands…", "جست‌وجوی صفحه، دارایی، استراتژی، دستور…")}
              role="combobox" aria-expanded aria-controls="cmd-list" aria-activedescendant={list[idx]?.id}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown") { e.preventDefault(); setIdx((i) => Math.min(i + 1, list.length - 1)); }
                if (e.key === "ArrowUp") { e.preventDefault(); setIdx((i) => Math.max(i - 1, 0)); }
                if (e.key === "Enter") run(list[idx]);
                if (e.key === "Escape") onClose();
              }}
              className="h-14 flex-1 bg-transparent text-[15px] text-fg placeholder:text-fg-3 focus:outline-none" />
          </div>
          <ul id="cmd-list" role="listbox" className="max-h-[52vh] overflow-y-auto p-2">
            {list.map((c, i) => (
              <li key={c.group + c.id} id={c.id} role="option" aria-selected={i === idx} onMouseEnter={() => setIdx(i)} onClick={() => run(c)}
                className={`flex cursor-pointer items-center gap-3 rounded-[11px] px-3 py-2.5 text-[13.5px] ${i === idx ? "bg-[var(--gold-soft)] text-fg" : "text-fg-2"}`}>
                <span className="w-24 shrink-0 text-[11px] text-fg-3">{c.group}</span><span className="truncate">{c.label}</span>
                {i === idx && <CornerDownLeft size={14} className="ms-auto text-fg-3" />}
              </li>
            ))}
            {!list.length && <li className="px-3 py-6 text-center text-[13px] text-fg-3">{t("noData")}</li>}
          </ul>
          <div className="border-t border-[var(--glass-border)] px-4 py-2 text-[11px] text-fg-3">{L("Trading actions are not available from the palette by design.", "عملیات معاملاتی عمداً از این بخش در دسترس نیست.")}</div>
        </Glass>
      </div>
    </div>
  );
}
