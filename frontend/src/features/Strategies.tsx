import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Archive, Copy, GitCompare, History, LayoutGrid, Plus, Rows3 } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Modal, PageHeader, Segmented, Switch } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { strategies as seed } from "@/mocks/data";
import { useBackend } from "@/hooks/useBackend";
import { apiGet, apiPost, type StrategyRow } from "@/services/api";

const fromApi = (r: StrategyRow) => ({
  id: r.id, name: r.name, version: r.version ?? 0, instrument: "any", tf: "any", type: r.source_type ?? "DSL",
  status: r.archived ? "archived" : r.status.toLowerCase(), win: null, pf: null, dd: null, trades: r.backtest_runs,
  backtest: r.backtest_runs ? "run" : "not_run", validation: (r.validation_status ?? "unvalidated").toLowerCase(), updated: r.updated_at, live: true,
});

type S = (typeof seed)[number];
export default function Strategies() {
  const { L, t, fmtDate } = useI18n();
  const nav = useNavigate();
  const [view, setView] = useState<"table" | "cards">("table");
  const be = useBackend();
  const [list, setList] = useState<S[]>(seed);
  const [live, setLive] = useState(false);
  const load = useCallback(() => apiGet<StrategyRow[]>("/strategies?include_archived=true").then((r) => { setList(r.map(fromApi) as S[]); setLive(true); }).catch(() => setLive(false)), []);
  useEffect(() => { if (be.status === "up") void load(); }, [be.status, load]);
  const [hist, setHist] = useState<S | null>(null);
  const [sel, setSel] = useState<string[]>([]);
  const dash = <span className="text-fg-3" title={L("No validated backtest yet — not fabricated.", "بک‌تست معتبری وجود ندارد — عدد ساختگی نمایش داده نمی‌شود.")}>—</span>;
  const vtone = (v: string) => (v === "valid" ? "pos" : v === "invalid" ? "neg" : "neutral") as "pos" | "neg" | "neutral";
  const dup = (s: S) => { if (live) { void apiPost(`/strategies/${s.id}/duplicate`, {}).then(load).then(() => toast({ kind: "success", title: L("Duplicated", "کپی شد") })); return; } setList((l) => [...l, { ...s, id: s.id + "-copy" + l.length, name: s.name + " (copy)", version: 1, status: "draft" }]); toast({ kind: "success", title: L("Duplicated (local demo)", "کپی شد (نمایشی محلی)") }); };
  const archive = (s: S) => live ? void apiPost(`/strategies/${s.id}/archive?archived=${s.status !== "archived"}`, {}).then(load) : setList((l) => l.map((x) => (x.id === s.id ? { ...x, status: x.status === "archived" ? "draft" : "archived" } : x)));
  const actions = (s: S) => (
    <div className="flex items-center gap-1">
      <Switch label={L("Active (paper)", "فعال (کاغذی)")} checked={s.status === "paper"} disabled={s.status === "archived" || s.validation !== "valid"} onChange={(v) => { setList((l) => l.map((x) => (x.id === s.id ? { ...x, status: v ? "paper" : "draft" } : x))); toast({ kind: "info", title: L("Paper status only — no signals are generated in Phase 0.", "فقط وضعیت کاغذی — در فاز صفر سیگنالی تولید نمی‌شود.") }); }} />
      <Button size="sm" variant="ghost" aria-label="Edit" onClick={() => nav("/builder")}>{L("Edit", "ویرایش")}</Button>
      <Button size="sm" variant="ghost" aria-label="Duplicate" onClick={() => dup(s)}><Copy size={14} /></Button>
      <Button size="sm" variant="ghost" aria-label="History" onClick={() => setHist(s)}><History size={14} /></Button>
      <Button size="sm" variant="ghost" aria-label="Archive" onClick={() => archive(s)}><Archive size={14} /></Button>
    </div>
  );
  return (
    <div>
      <PageHeader title={t("strategies")} demo={!live} subtitle={L("Performance columns stay empty until a real, validated backtest exists.", "تا زمان وجود بک‌تست واقعی و معتبر، ستون‌های عملکرد خالی می‌مانند.")}
        actions={<>
          <Segmented label="View" size="sm" value={view} onChange={setView} options={[{ value: "table", label: "▤ " + L("Table", "جدول") }, { value: "cards", label: "▦ " + L("Cards", "کارت") }]} />
          <Button icon={<GitCompare size={15} />} disabledReason={sel.length < 2 ? L("Select two strategies", "دو استراتژی انتخاب کنید") : undefined} onClick={() => toast({ kind: "info", title: t("phaseNext") })}>{L("Compare", "مقایسه")}</Button>
          <Button variant="primary" icon={<Plus size={15} />} onClick={() => nav("/builder")}>{L("New strategy", "استراتژی جدید")}</Button>
        </>} />
      {view === "table" ? (
        <Card bodyClass="p-0" demo={!live} title={<span className="flex items-center gap-2"><Rows3 size={15} />{L("All strategies", "همه استراتژی‌ها")}</span>}>
          <DataTable caption="Strategies" rowKey={(r) => r.id} rows={list} columns={[
            { key: "x", header: "", render: (r) => <input type="checkbox" aria-label={`Select ${r.name}`} checked={sel.includes(r.id)} onChange={() => setSel((s) => s.includes(r.id) ? s.filter((y) => y !== r.id) : [...s, r.id])} className="accent-[var(--gold)]" /> },
            { key: "n", header: L("Name", "نام"), sort: (r) => r.name, render: (r) => <b>{r.name}</b> },
            { key: "v", header: L("Version", "نسخه"), num: true, render: (r) => `v${r.version}` },
            { key: "i", header: L("Instrument", "دارایی"), render: (r) => r.instrument }, { key: "tf", header: "TF", render: (r) => r.tf },
            { key: "ty", header: L("Type", "نوع"), render: (r) => <span className="text-fg-2">{r.type}</span> },
            { key: "st", header: L("Status", "وضعیت"), render: (r) => <Badge tone={r.status === "paper" ? "teal" : r.status === "archived" ? "neutral" : "gold"}>{r.status}</Badge> },
            { key: "w", header: L("Win rate", "نرخ برد"), render: () => dash }, { key: "pf", header: "PF", render: () => dash }, { key: "dd", header: "DD", render: () => dash },
            { key: "tr", header: L("Backtests", "بک‌تست‌ها"), num: true, render: (r) => r.trades },
            { key: "bt", header: L("Backtest", "بک‌تست"), render: (r) => r.trades ? <Button size="sm" variant="ghost" onClick={() => nav("/backtest")}>{L("open", "مشاهده")}</Button> : <Badge>{L("not run", "اجرا نشده")}</Badge> },
            { key: "va", header: L("Validation", "اعتبارسنجی"), render: (r) => <Badge tone={vtone(r.validation)}>{r.validation}</Badge> },
            { key: "a", header: "", render: actions },
          ]} />
        </Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 2xl:grid-cols-4">
          {list.map((s) => (
            <Card key={s.id} title={<span className="flex items-center gap-2"><LayoutGrid size={14} />{s.name}</span>} subtitle={`v${s.version} · ${s.instrument} · ${s.tf} · ${s.type}`} demo={!live}>
              <div className="flex flex-wrap gap-1.5"><Badge tone={s.status === "paper" ? "teal" : "gold"}>{s.status}</Badge><Badge tone={vtone(s.validation)}>{s.validation}</Badge><Badge>{L("backtest: not run", "بک‌تست: اجرا نشده")}</Badge></div>
              <div className="mt-3 grid grid-cols-3 gap-2 text-center text-[12px]">{["Win rate", "PF", "Max DD"].map((k) => <div key={k} className="rounded-lg bg-surface-2 py-2"><div className="text-fg-3">{k}</div><div>—</div></div>)}</div>
              <div className="mt-3">{actions(s)}</div>
            </Card>
          ))}
        </div>
      )}
      <Modal open={!!hist} onClose={() => setHist(null)} title={`${L("Change history", "تاریخچه تغییرات")} — ${hist?.name}`}>
        {hist && <ol className="relative space-y-3 border-s border-line ps-4">
          {Array.from({ length: hist.version }, (_, k) => hist.version - k).map((v) => (
            <li key={v}><div className="text-[13px] font-semibold">v{v} {v === hist.version && <Badge tone="gold">current</Badge>}</div><div className="num text-[12px] text-fg-3">{fmtDate(new Date(new Date(hist.updated).getTime() - (hist.version - v) * 86400000 * 3))}</div><div className="text-[12px] text-fg-2">{v === 1 ? L("Initial version", "نسخه اولیه") : L("Adjusted entry rules (demo record)", "تغییر قوانین ورود (رکورد نمایشی)")}</div></li>
          ))}
        </ol>}
      </Modal>
    </div>
  );
}
