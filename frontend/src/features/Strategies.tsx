import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Archive, Copy, GitCompare, History, LayoutGrid, Plus, Radar, Rows3 } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Modal, PageHeader, Segmented, StateView } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { apiGet, apiPost, type StrategyRow } from "@/services/api";

const fromApi = (r: StrategyRow) => ({
  id: r.id, name: r.name, version: r.version ?? 0, instrument: "any", tf: "any", type: r.source_type ?? "DSL",
  status: r.archived ? "archived" : r.status.toLowerCase(), win: null, pf: null, dd: null, trades: r.backtest_runs,
  backtest: r.backtest_runs ? "run" : "not_run", validation: (r.validation_status ?? "unvalidated").toLowerCase(), updated: r.updated_at, live: true,
});

type S = ReturnType<typeof fromApi> & { version_id?: string | null };
interface Detail { versions: { version: number; id: string; created_at: string; source_type: string }[] }
interface HistRow { at: string; action: string; after: Record<string, unknown> | null }
export default function Strategies() {
  const { L, t, fmtDate } = useI18n();
  const nav = useNavigate();
  const [view, setView] = useState<"table" | "cards">("table");
  const be = useBackend();
  const [list, setList] = useState<S[]>([]);
  const [live, setLive] = useState(false);
  const load = useCallback(() => apiGet<StrategyRow[]>("/strategies?include_archived=true").then((r) => { setList(r.map((x) => ({ ...fromApi(x), version_id: x.version_id }))); setLive(true); }).catch(() => setLive(false)), []);
  const [detail, setDetail] = useState<{ d: Detail; h: HistRow[] } | null>(null);
  useEffect(() => { if (be.status === "up") void load(); }, [be.status, load]);
  const [hist, setHist] = useState<S | null>(null);
  const [sel, setSel] = useState<string[]>([]);
  const dash = <span className="text-fg-3" title={L("No validated backtest yet — not fabricated.", "بک‌تست معتبری وجود ندارد — عدد ساختگی نمایش داده نمی‌شود.")}>—</span>;
  const vtone = (v: string) => (v === "valid" ? "pos" : v === "invalid" ? "neg" : "neutral") as "pos" | "neg" | "neutral";
  const dup = (s: S) => { void apiPost(`/strategies/${s.id}/duplicate`, {}).then(load).then(() => toast({ kind: "success", title: L("Duplicated", "کپی شد") })); };
  const archive = (s: S) => void apiPost(`/strategies/${s.id}/archive?archived=${s.status !== "archived"}`, {}).then(load);
  const openHist = async (s: S) => {
    setHist(s); setDetail(null);
    try { const [d, h] = await Promise.all([apiGet<Detail>(`/strategies/${s.id}`), apiGet<HistRow[]>(`/strategies/${s.id}/history`)]); setDetail({ d, h }); } catch { setDetail({ d: { versions: [] }, h: [] }); }
  };
  const scan = async (s: S) => {
    if (!s.version_id) return;
    try {
      const r = await apiPost<{ direction: string | null; reasons: string[]; data_class: string; bar_time: string | null }>("/signals/scan", { strategy_version_id: s.version_id, symbol: "XAUUSD", timeframe: "H1", data_source: "DEMO" });
      toast({ kind: r.direction ? "success" : "info", title: r.direction ? `${r.direction} — ${s.name} (${r.data_class})` : L("No signal on the last closed bar", "روی آخرین کندل بسته سیگنالی نیست"), body: r.reasons.join("; ") || L("Scanned on DEMO candles; import a dataset for real data.", "روی کندل نمایشی اسکن شد؛ برای داده واقعی دیتاست وارد کنید.") });
    } catch (e) { toast({ kind: "warn", title: L("Scan failed", "اسکن ناموفق"), body: (e as Error).message }); }
  };
  const actions = (s: S) => (
    <div className="flex items-center gap-1">
      <Button size="sm" variant="ghost" aria-label="Scan signal" onClick={() => scan(s)}><Radar size={14} /></Button>
      <Button size="sm" variant="ghost" aria-label="Edit" onClick={() => nav("/builder")}>{L("Edit", "ویرایش")}</Button>
      <Button size="sm" variant="ghost" aria-label="Duplicate" onClick={() => dup(s)}><Copy size={14} /></Button>
      <Button size="sm" variant="ghost" aria-label="History" onClick={() => openHist(s)}><History size={14} /></Button>
      <Button size="sm" variant="ghost" aria-label="Archive" onClick={() => archive(s)}><Archive size={14} /></Button>
    </div>
  );
  return (
    <div>
      <PageHeader title={t("strategies")} demo={!live} subtitle={L("Performance columns stay empty until a real, validated backtest exists.", "تا زمان وجود بک‌تست واقعی و معتبر، ستون‌های عملکرد خالی می‌مانند.")}
        actions={<>
          <Segmented label="View" size="sm" value={view} onChange={setView} options={[{ value: "table", label: "▤ " + L("Table", "جدول") }, { value: "cards", label: "▦ " + L("Cards", "کارت") }]} />
          <Button icon={<GitCompare size={15} />} disabledReason={sel.length < 2 ? L("Select two strategies", "دو استراتژی انتخاب کنید") : undefined} onClick={() => nav(`/backtest?compare=${sel.join(",")}`)}>{L("Compare", "مقایسه")}</Button>
          <Button variant="primary" icon={<Plus size={15} />} onClick={() => nav("/builder")}>{L("New strategy", "استراتژی جدید")}</Button>
        </>} />
      {!live && <StateView kind="disconnected" body={L("Strategies are stored by the local backend, which is not reachable.", "استراتژی‌ها در Backend محلی ذخیره می‌شوند که در دسترس نیست.")} />}
      {live && view === "table" ? (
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
      ) : live && (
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
        {hist && !detail && <StateView kind="loading" />}
        {hist && detail && <>
          <ol className="relative space-y-3 border-s border-line ps-4">
            {detail.d.versions.map((v, i) => (
              <li key={v.id}><div className="text-[13px] font-semibold">v{v.version} {i === 0 && <Badge tone="gold">current</Badge>} <Badge>{v.source_type}</Badge></div><div className="num text-[12px] text-fg-3">{fmtDate(v.created_at)}</div></li>
            ))}
          </ol>
          <div className="mt-4 text-[12.5px] font-semibold">{L("Audit trail", "رد ممیزی")}</div>
          <ul className="mt-1 grid gap-1 text-[12px]">{detail.h.map((h, i) => <li key={i} className="flex justify-between rounded-lg bg-surface-2 px-3 py-1.5"><span>{h.action}</span><span className="num text-fg-3">{fmtDate(h.at)}</span></li>)}</ul>
        </>}
      </Modal>
    </div>
  );
}
