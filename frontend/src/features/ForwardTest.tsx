import { useCallback, useEffect, useState } from "react";
import { Pause, Play, Plus, SkipForward, Scale } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Field, Notice, PageHeader, Segmented, StateView, Stat, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { useAccounts } from "./common";
import { apiGet, apiPost, type DatasetRow, type StrategyRow } from "@/services/api";

/** Increment 6: forward testing. Forward results are kept and shown separately from backtests; a side-by-side view compares them. */
export interface ForwardMetrics {
  trade_count: number; win_rate: number | null; profit_factor: number | null; expectancy: string | null; net_profit: string | null;
  average_win: string | null; average_loss: string | null; max_drawdown_amount: string | null; max_drawdown: number; sharpe_per_trade: number | null;
  sortino_per_trade: number | null; ratio_method: string; exposure: number | null; max_consecutive_losses: number; average_slippage: string | null;
  total_commission: string | null; total_swap: string | null; total_spread_cost: string | null; total_costs: string | null; final_equity: string | null; warnings: string[];
}
export interface ForwardRun {
  id: string; name: string; mode: "LIVE" | "REPLAY"; status: string; label: string; strategy_version: number; strategy_definition_sha256: string;
  symbol: string; timeframe: string; data_source: string; data_class: string; config_sha256: string; engine_version: string; initial_equity: string;
  cursor_bar_time: string | null; decisions: number; chain_sha256: string; last_error: string | null; account_id: string;
}
export interface ForwardTrade {
  id: string; side: string; volume: string; status: string; entry_time: string; entry_price: string; entry_spread: string; entry_slippage: string;
  exit_time: string | null; exit_price: string | null; exit_reason: string | null; commission: string | null; swap: string | null; net_pnl: string | null;
}
export interface ForwardReport { run: ForwardRun; metrics: ForwardMetrics; trades: ForwardTrade[]; open_trades: number; result_sha256: string;
  chain: { valid: boolean; broken_at_seq: number | null; decisions: number } }
export interface CompareResult { rows: { metric: string; forward: unknown; backtest: unknown; difference: string | null }[]; warnings: string[]; note: string;
  forward: { mode: string; data_class: string }; backtest: { id: string; data_class: string } }
interface BacktestListRow { id: string; created_at: string; symbol: string; timeframe: string; data_class: string | null; strategy_version_id: string | null }
interface ProviderRow { id: string; name?: string }

const TFS = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] as const;
const pct = (v: number | null | undefined) => (v == null ? "—" : `${(v * 100).toFixed(2)}%`);
const num = (v: unknown) => (v == null || v === "" ? "—" : String(v));

/** Pure view of one run's report: metrics, warnings, trades and traceability. */
export function ForwardReportView({ r }: { r: ForwardReport }) {
  const { L } = useI18n();
  const m = r.metrics;
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={r.run.mode === "REPLAY" ? "warn" : "teal"}>{r.run.mode === "REPLAY" ? L("REPLAY — historical, not live", "بازپخش — تاریخی، نه زنده") : L("LIVE forward (paper)", "فوروارد زنده (کاغذی)")}</Badge>
        <Badge tone={r.run.data_class === "REAL" ? "pos" : "warn"}>{r.run.data_class}</Badge>
        <Badge tone="neutral">{r.run.status}</Badge>
        <Badge tone={r.chain.valid ? "pos" : "neg"}>{r.chain.valid ? L("Record chain intact", "زنجیره ثبت سالم") : L(`Chain broken at #${r.chain.broken_at_seq}`, `زنجیره در #${r.chain.broken_at_seq} شکسته`)}</Badge>
      </div>
      {m.warnings.map((w) => <Notice key={w} tone="warn"><span dir="auto">{w}</span></Notice>)}
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <Stat label={L("Trades", "معاملات")} value={String(m.trade_count)} />
        <Stat label={L("Win rate", "نرخ برد")} value={pct(m.win_rate)} />
        <Stat label="Profit factor" value={m.profit_factor == null ? "—" : m.profit_factor.toFixed(2)} />
        <Stat label={L("Net profit", "سود خالص")} value={num(m.net_profit)} />
        <Stat label={L("Expectancy", "امید ریاضی")} value={num(m.expectancy)} />
        <Stat label={L("Max drawdown", "حداکثر افت")} value={`${pct(m.max_drawdown)} (${num(m.max_drawdown_amount)})`} />
        <Stat label={L("Avg win / loss", "میانگین برد / باخت")} value={`${num(m.average_win)} / ${num(m.average_loss)}`} />
        <Stat label={L("Max consecutive losses", "بیشترین باخت متوالی")} value={String(m.max_consecutive_losses)} />
        <Stat label="Sharpe" value={num(m.sharpe_per_trade)} hint={m.ratio_method} />
        <Stat label="Sortino" value={num(m.sortino_per_trade)} hint={m.ratio_method} />
        <Stat label={L("Exposure", "حضور در بازار")} value={pct(m.exposure)} />
        <Stat label={L("Avg slippage", "میانگین لغزش")} value={num(m.average_slippage)} />
        <Stat label={L("Commission", "کمیسیون")} value={num(m.total_commission)} />
        <Stat label={L("Swap", "سواپ")} value={num(m.total_swap)} />
        <Stat label={L("Spread cost", "هزینه اسپرد")} value={num(m.total_spread_cost)} />
        <Stat label={L("Total costs", "کل هزینه‌ها")} value={num(m.total_costs)} />
      </div>
      <p className="text-[11.5px] text-fg-3">{L("Sharpe and Sortino are per trade and not annualised.", "شارپ و سورتینو به‌ازای هر معامله‌اند و سالانه نشده‌اند.")}</p>
      <div className="min-w-0 overflow-x-auto"><DataTable caption={L("Forward trades", "معاملات فوروارد")} rowKey={(t) => t.id} rows={r.trades} pageSize={10}
        empty={L("No trades yet", "هنوز معامله‌ای نیست")} columns={[
          { key: "s", header: L("Side", "جهت"), render: (t) => <Badge tone={t.side === "BUY" ? "pos" : "neg"}>{t.side}</Badge> },
          { key: "e", header: L("Entry (UTC)", "ورود (UTC)"), render: (t) => <span dir="ltr" className="num text-[12px]">{t.entry_time.slice(0, 16)} @ {t.entry_price}</span> },
          { key: "x", header: L("Exit", "خروج"), render: (t) => t.exit_time ? <span dir="ltr" className="num text-[12px]">{t.exit_time.slice(0, 16)} @ {t.exit_price} · {t.exit_reason}</span> : <Badge tone="teal">{L("open", "باز")}</Badge> },
          { key: "c", header: L("Spread / slippage", "اسپرد / لغزش"), render: (t) => <span className="num text-[12px]">{t.entry_spread} / {t.entry_slippage}</span> },
          { key: "p", header: L("Net P&L", "سود و زیان خالص"), num: true, render: (t) => num(t.net_pnl) }]} /></div>
      <div dir="ltr" className="grid gap-1 rounded-[12px] bg-surface-2 p-3 font-mono text-[11px] text-fg-2">
        <div>engine {r.run.engine_version} · strategy v{r.run.strategy_version} {r.run.strategy_definition_sha256.slice(0, 16)}…</div>
        <div>config_sha256 {r.run.config_sha256}</div><div>result_sha256 {r.result_sha256}</div><div>chain_head {r.run.chain_sha256}</div>
        <div>data {r.run.data_source}</div>
      </div>
    </div>
  );
}

/** Side by side, never merged. */
export function CompareView({ c }: { c: CompareResult }) {
  const { L } = useI18n();
  return (
    <div className="grid gap-2">
      <p className="text-[12px] text-fg-3">{L("Forward and backtest results are stored separately and never merged.", "نتایج فوروارد و بک‌تست جداگانه ذخیره می‌شوند و هرگز ادغام نمی‌شوند.")}</p>
      {c.warnings.map((w) => <Notice key={w} tone="warn"><span dir="auto">{w}</span></Notice>)}
      <DataTable caption={L("Forward vs backtest", "فوروارد در برابر بک‌تست")} rowKey={(r) => r.metric} rows={c.rows} pageSize={20} columns={[
        { key: "m", header: L("Metric", "شاخص"), render: (r) => r.metric },
        { key: "f", header: `${L("Forward", "فوروارد")} (${c.forward.mode})`, num: true, render: (r) => num(r.forward) },
        { key: "b", header: `${L("Backtest", "بک‌تست")} (${c.backtest.data_class})`, num: true, render: (r) => num(r.backtest) },
        { key: "d", header: L("Difference", "اختلاف"), num: true, render: (r) => num(r.difference) }]} />
    </div>
  );
}

export default function ForwardTest() {
  const { L } = useI18n();
  const be = useBackend();
  const accounts = useAccounts(0);
  const [runs, setRuns] = useState<ForwardRun[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [strategies, setStrategies] = useState<StrategyRow[]>([]);
  const [datasets, setDatasets] = useState<DatasetRow[]>([]);
  const [providers, setProviders] = useState<ProviderRow[]>([]);
  const [backtests, setBacktests] = useState<BacktestListRow[]>([]);
  const [mode, setMode] = useState<"REPLAY" | "LIVE">("REPLAY");
  const [form, setForm] = useState({ version: "", symbol: "XAUUSD", tf: "H1" as (typeof TFS)[number], volume: "0.1", dataset: "", spread: "0.3", slippage: "0", balance: "10000", provider: "", account: "" });
  const [sel, setSel] = useState<ForwardReport | null>(null);
  const [cmp, setCmp] = useState<CompareResult | null>(null);
  const [bt, setBt] = useState("");
  const [busy, setBusy] = useState(false);
  const offline = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.") : undefined;
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  const load = useCallback(async () => {
    const [r, s, d, p, b] = await Promise.allSettled([apiGet<ForwardRun[]>("/forward/runs"), apiGet<StrategyRow[]>("/strategies"), apiGet<DatasetRow[]>("/datasets"),
      apiGet<{ providers: ProviderRow[] }>("/market/providers"), apiGet<BacktestListRow[]>("/backtests")]);
    if (r.status === "fulfilled") setRuns(r.value);
    if (s.status === "fulfilled") setStrategies(s.value.filter((x) => x.version_id && !x.archived));
    if (d.status === "fulfilled") setDatasets(d.value);
    if (p.status === "fulfilled") setProviders(p.value.providers);
    if (b.status === "fulfilled") setBacktests(b.value);
    setLoaded(true);
  }, []);
  useEffect(() => { if (be.status === "up") void load(); }, [be.status, load]);
  const open = async (id: string) => { setCmp(null); try { setSel(await apiGet<ForwardReport>(`/forward/runs/${id}`, 20000)); } catch (e) { toast({ kind: "warn", title: L("Failed", "ناموفق"), body: (e as Error).message }); } };

  const paper = accounts.list.filter((a) => a.account_type === "PAPER" && a.broker !== "REPLAY" && !a.archived);
  const dsMatch = datasets.filter((d) => d.symbol === form.symbol && d.timeframe === form.tf);
  const block = offline ?? (!form.version ? L("Choose a strategy version.", "نسخه استراتژی را انتخاب کنید.")
    : mode === "REPLAY" && !form.dataset ? L("Choose a stored dataset of this symbol and timeframe.", "یک دیتاست ذخیره‌شده با همین نماد و تایم‌فریم انتخاب کنید.")
      : mode === "LIVE" && !form.provider ? L("Choose the market-data provider whose ticks build the bars.", "Provider داده‌ای که تیک‌هایش کندل می‌سازد را انتخاب کنید.")
        : mode === "LIVE" && !form.account ? L("Choose a paper account.", "یک حساب کاغذی انتخاب کنید.") : busy ? "…" : undefined);
  const create = async () => {
    setBusy(true);
    const body = mode === "REPLAY"
      ? { mode, strategy_version_id: form.version, symbol: form.symbol, timeframe: form.tf, volume: form.volume, dataset_id: form.dataset, spread: form.spread, slippage: form.slippage, initial_balance: form.balance }
      : { mode, strategy_version_id: form.version, symbol: form.symbol, timeframe: form.tf, volume: form.volume, provider_id: form.provider, account_id: form.account };
    try { const r = await apiPost<ForwardRun>("/forward/runs", body); toast({ kind: "success", title: L("Forward run created", "اجرای فوروارد ساخته شد") }); await load(); await open(r.id); }
    catch (e) { toast({ kind: "warn", title: L("Not created", "ساخته نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const act = async (id: string, action: "start" | "stop" | "step") => {
    setBusy(true);
    try { await apiPost(`/forward/runs/${id}/${action}${action === "step" ? "?max_bars=100000" : ""}`, {}, 300000); await load(); await open(id); }
    catch (e) { toast({ kind: "warn", title: L("Failed", "ناموفق"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  const compare = async () => {
    if (!sel || !bt) return;
    try { setCmp(await apiGet<CompareResult>(`/forward/runs/${sel.run.id}/compare?backtest_id=${bt}`, 20000)); }
    catch (e) { toast({ kind: "warn", title: L("Failed", "ناموفق"), body: (e as Error).message }); }
  };

  return (
    <div>
      <PageHeader title={L("Forward Testing", "آزمون فوروارد")} demo={false} subtitle={L("Evaluates a fixed strategy version only on newly closed, provenance-labelled bars and records each decision when it happens. Entries are paper orders through the risk engine.", "یک نسخه ثابت استراتژی را فقط روی کندل‌های تازه بسته‌شده و دارای منشأ ارزیابی می‌کند و هر تصمیم را در لحظه وقوع ثبت می‌کند. ورودها سفارش کاغذی از مسیر موتور ریسک‌اند.")} />
      <div className="grid gap-3 xl:grid-cols-[380px_1fr]">
        <div className="grid content-start gap-3">
          <Card title={<span className="flex items-center gap-2"><Plus size={15} />{L("New forward run", "اجرای فوروارد جدید")}</span>}>
            <div className="grid gap-3">
              <Segmented label={L("Mode", "حالت")} value={mode} onChange={setMode} options={[{ value: "REPLAY", label: L("Replay dataset", "بازپخش دیتاست") }, { value: "LIVE", label: L("Live provider data", "داده زنده Provider") }]} />
              {mode === "REPLAY" && <Notice tone="warn">{L("Replay walks a stored historical dataset bar by bar. It is labelled REPLAY everywhere and is not live evidence.", "بازپخش، دیتاست تاریخی ذخیره‌شده را کندل‌به‌کندل طی می‌کند؛ همه‌جا برچسب REPLAY دارد و شاهد زنده نیست.")}</Notice>}
              <Field label={L("Strategy version", "نسخه استراتژی")}>{(id) => <select id={id} className={inputCls} value={form.version} onChange={(e) => set("version", e.target.value)}>
                <option value="">—</option>{strategies.map((s) => <option key={s.version_id} value={s.version_id!}>{s.name} · v{s.version}</option>)}</select>}</Field>
              <div className="grid grid-cols-3 gap-2">
                <Field label={L("Symbol", "نماد")}>{(id) => <select id={id} className={inputCls} value={form.symbol} onChange={(e) => set("symbol", e.target.value)}>{["XAUUSD", "IR-GOLD18", "IR-MELTED", "IR-EMAMI"].map((s) => <option key={s}>{s}</option>)}</select>}</Field>
                <Field label="Timeframe">{(id) => <select id={id} className={inputCls} value={form.tf} onChange={(e) => set("tf", e.target.value)}>{TFS.map((x) => <option key={x}>{x}</option>)}</select>}</Field>
                <Field label={L("Volume (lots)", "حجم (لات)")}>{(id) => <input id={id} dir="ltr" className={inputCls} value={form.volume} onChange={(e) => set("volume", e.target.value)} />}</Field>
              </div>
              {mode === "REPLAY" ? (<>
                <Field label={L("Dataset", "دیتاست")}>{(id) => <select id={id} className={inputCls} value={form.dataset} onChange={(e) => set("dataset", e.target.value)}>
                  <option value="">—</option>{dsMatch.map((d) => <option key={d.id} value={d.id}>{d.data_class} · {d.bar_count} · {d.first_bar.slice(0, 10)}→{d.last_bar.slice(0, 10)}</option>)}</select>}</Field>
                <div className="grid grid-cols-3 gap-2">
                  <Field label={L("Spread", "اسپرد")}>{(id) => <input id={id} dir="ltr" className={inputCls} value={form.spread} onChange={(e) => set("spread", e.target.value)} />}</Field>
                  <Field label={L("Slippage", "لغزش")}>{(id) => <input id={id} dir="ltr" className={inputCls} value={form.slippage} onChange={(e) => set("slippage", e.target.value)} />}</Field>
                  <Field label={L("Start balance", "موجودی اولیه")}>{(id) => <input id={id} dir="ltr" className={inputCls} value={form.balance} onChange={(e) => set("balance", e.target.value)} />}</Field>
                </div></>) : (<>
                <Field label="Provider">{(id) => <select id={id} className={inputCls} value={form.provider} onChange={(e) => set("provider", e.target.value)}>
                  <option value="">—</option>{providers.map((p) => <option key={p.id} value={p.id}>{p.name ?? p.id}</option>)}</select>}</Field>
                <Field label={L("Paper account", "حساب کاغذی")}>{(id) => <select id={id} className={inputCls} value={form.account} onChange={(e) => set("account", e.target.value)}>
                  <option value="">—</option>{paper.map((a) => <option key={a.id} value={a.id}>{a.alias} · {a.currency}</option>)}</select>}</Field>
                <p className="text-[11.5px] text-fg-3">{L("Bars that closed before the run starts are history only. A bar seen more than one bar late is recorded as skipped, never traded after the fact.", "کندل‌های بسته‌شده پیش از شروع فقط تاریخچه‌اند. کندلی که بیش از یک کندل دیر دیده شود «ردشده» ثبت می‌شود و هرگز بعداً معامله نمی‌شود.")}</p></>)}
              <Button variant="primary" icon={<Plus size={15} />} disabledReason={block} onClick={create}>{L("Create run", "ساخت اجرا")}</Button>
            </div>
          </Card>
        </div>
        <div className="grid min-w-0 content-start gap-3">
          <Card title={L("Forward runs", "اجراهای فوروارد")} bodyClass="p-0">
            {!loaded ? <StateView kind="loading" /> : runs.length === 0 ? <StateView kind="empty" title={L("No forward runs yet", "هنوز اجرای فورواردی نیست")} /> : (
              <div className="min-w-0 overflow-x-auto"><DataTable caption="Forward runs" rowKey={(r) => r.id} rows={runs} pageSize={8} columns={[
                { key: "n", header: L("Run", "اجرا"), render: (r) => <button className="font-medium text-fg underline-offset-2 hover:underline" onClick={() => open(r.id)}>{r.name}</button> },
                { key: "m", header: L("Mode", "حالت"), render: (r) => <Badge tone={r.mode === "REPLAY" ? "warn" : "teal"}>{r.mode}</Badge> },
                { key: "c", header: L("Data", "داده"), render: (r) => <Badge tone={r.data_class === "REAL" ? "pos" : "warn"}>{r.data_class}</Badge> },
                { key: "s", header: L("Status", "وضعیت"), render: (r) => r.status },
                { key: "d", header: L("Decisions", "تصمیم‌ها"), num: true, render: (r) => r.decisions },
                { key: "a", header: "", render: (r) => <span className="flex gap-1">
                  {r.status !== "RUNNING" && r.status !== "COMPLETED" && <Button size="sm" variant="ghost" aria-label={L("Start", "شروع")} icon={<Play size={14} />} disabledReason={offline} onClick={() => act(r.id, "start")} />}
                  {r.status === "RUNNING" && <Button size="sm" variant="ghost" aria-label={L("Stop", "توقف")} icon={<Pause size={14} />} onClick={() => act(r.id, "stop")} />}
                  {r.status === "RUNNING" && <Button size="sm" variant="ghost" aria-label={L("Process new bars", "پردازش کندل‌های جدید")} icon={<SkipForward size={14} />} disabledReason={busy ? "…" : undefined} onClick={() => act(r.id, "step")} />}
                </span> }]} /></div>)}
          </Card>
          {sel && (
            <Card title={sel.run.name} subtitle={`${sel.run.symbol} · ${sel.run.timeframe}`}>
              <ForwardReportView r={sel} />
              <div className="mt-4 grid gap-2">
                <div className="flex flex-wrap items-end gap-2">
                  <Field label={L("Compare with backtest", "مقایسه با بک‌تست")}>{(id) => <select id={id} className={inputCls} value={bt} onChange={(e) => setBt(e.target.value)}>
                    <option value="">—</option>{backtests.map((b) => <option key={b.id} value={b.id}>{b.symbol} {b.timeframe} · {b.data_class ?? "?"} · {b.created_at.slice(0, 16)}</option>)}</select>}</Field>
                  <Button icon={<Scale size={15} />} disabledReason={!bt ? L("Choose a backtest.", "یک بک‌تست انتخاب کنید.") : undefined} onClick={compare}>{L("Compare", "مقایسه")}</Button>
                </div>
                {cmp && <CompareView c={cmp} />}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
