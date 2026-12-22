import { useEffect, useMemo, useState } from "react";
import { FileUp, FlaskConical, Play } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Field, Notice, PageHeader, Segmented, StateView, Tabs, inputCls } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { apiGet, apiPost, type BacktestResult, type Stats, type ContractSpecRow, type DatasetRow, type ReproduceResult, type StrategyRow, type WalkForwardResult } from "@/services/api";
import { CLASS_TONE } from "./Datasets";

const TFS = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"] as const;
const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${(v * 100).toFixed(d)}%`);
const num = (v: number | string | null | undefined, d = 2) => (v == null ? "—" : Number(v).toFixed(d));
const usd = (v: number | string | null | undefined) => (v == null ? "—" : `${Number(v) < 0 ? "-" : ""}$${Math.abs(Number(v)).toFixed(2)}`);

export default function Backtest() {
  const { L, t, fmtDate } = useI18n();
  const be = useBackend();
  const [strategies, setStrategies] = useState<StrategyRow[]>([]);
  const [sid, setSid] = useState("");
  const [symbol, setSymbol] = useState("XAUUSD");
  const [tf, setTf] = useState<(typeof TFS)[number]>("H1");
  const [bars, setBars] = useState("3000");
  const [source, setSource] = useState<"DEMO" | "CSV" | "DATASET">("DEMO");
  const [datasets, setDatasets] = useState<DatasetRow[]>([]);
  const [dsId, setDsId] = useState("");
  const [repro, setRepro] = useState<ReproduceResult | null>(null);
  const [reproBusy, setReproBusy] = useState(false);
  const [csv, setCsv] = useState<{ name: string; text: string } | null>(null);
  const [capital, setCapital] = useState("100");
  const [lots, setLots] = useState("0.01");
  const [contract, setContract] = useState("");
  const [useSaved, setUseSaved] = useState(false);
  const [saved, setSaved] = useState<ContractSpecRow | null>(null);
  const [spread, setSpread] = useState("0.30");
  const [slip, setSlip] = useState("0.05");
  const [comm, setComm] = useState("0");
  const [oos, setOos] = useState("30");
  const [running, setRunning] = useState(false);
  const [res, setRes] = useState<BacktestResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState("summary");
  const [sizing, setSizing] = useState<"fixed" | "risk">("fixed");
  const [riskPct, setRiskPct] = useState("1");
  const [minLot, setMinLot] = useState("0.01");
  const [lotStep, setLotStep] = useState("0.01");
  const [grid, setGrid] = useState<Record<string, string>>({});
  const [wf, setWf] = useState<WalkForwardResult | null>(null);
  const [wfBusy, setWfBusy] = useState(false);
  const [wfErr, setWfErr] = useState<string | null>(null);
  const strat = strategies.find((x) => x.version_id === sid);
  const paramPaths = useMemo(() => {
    const d = strat?.definition as { indicators?: Record<string, { period: number }>; stop_loss?: { value: number }; take_profit?: { value: number } } | undefined;
    if (!d) return [] as { path: string; now: number }[];
    return [
      ...Object.entries(d.indicators ?? {}).map(([k, v]) => ({ path: `indicators.${k}.period`, now: v.period })),
      ...(d.stop_loss ? [{ path: "stop_loss.value", now: d.stop_loss.value }] : []),
      ...(d.take_profit ? [{ path: "take_profit.value", now: d.take_profit.value }] : []),
    ];
  }, [strat]);

  useEffect(() => { if (be.status === "up" && source === "DATASET") apiGet<DatasetRow[]>("/datasets").then(setDatasets).catch(() => setDatasets([])); }, [be.status, source]);
  useEffect(() => {
    if (be.status !== "up") return;
    apiGet<StrategyRow[]>("/strategies").then((s) => { setStrategies(s); setSid((x) => x || s[0]?.version_id || ""); }).catch(() => setStrategies([]));
  }, [be.status]);

  useEffect(() => {
    if (!useSaved || be.status !== "up") { setSaved(null); return; }
    apiGet<ContractSpecRow>(`/instruments/${symbol}/spec`).then(setSaved).catch(() => setSaved(null));
  }, [useSaved, symbol, be.status]);
  const savedMissing = saved ? [...(saved.contract_size ? [] : ["contract_size"]), ...saved.missing_for_sizing] : ["all"];
  const blocker = be.status !== "up" ? L("Backend is not reachable.", "Backend در دسترس نیست.")
    : useSaved && savedMissing.length ? L(`Saved spec for ${symbol} is incomplete (Risk Management page).`, `مشخصات ذخیره‌شده ${symbol} ناقص است (صفحه مدیریت ریسک).`)
    : !sid ? L("Choose a strategy.", "یک استراتژی انتخاب کنید.")
    : !useSaved && !(Number(contract) > 0) ? L("Enter the contract size from your broker's symbol specification.", "اندازه قرارداد را از مشخصات نماد بروکر وارد کنید.")
    : source === "CSV" && !csv ? L("Choose a CSV file.", "فایل CSV را انتخاب کنید.")
    : source === "DATASET" && !dsId ? L("Choose a stored dataset (Historical Data page).", "یک دیتاست ذخیره‌شده انتخاب کنید (صفحه داده‌های تاریخی).") : undefined;
  const pickDataset = (id: string) => { setDsId(id); const d = datasets.find((x) => x.id === id); if (d) { setSymbol(d.symbol); setTf(d.timeframe as typeof tf); } };
  const verifyRepro = async () => {
    if (!res?.id) return;
    setReproBusy(true);
    try { setRepro(await apiPost<ReproduceResult>(`/backtests/${res.id}/reproduce`, {}, 120000)); }
    catch (e) { toast({ kind: "warn", title: L("Cannot reproduce", "قابل بازتولید نیست"), body: (e as Error).message }); } finally { setReproBusy(false); }
  };

  const sizingBody = sizing === "risk" ? { sizing, risk_pct: riskPct, ...(useSaved ? {} : { min_lot: minLot, lot_step: lotStep }) } : { sizing };
  const specBody = useSaved ? { use_saved_spec: true } : { contract_size: contract, spread, commission_per_lot: comm };
  const baseBody = () => ({
    strategy_version_id: sid, symbol, timeframe: tf, data_source: source, bars: Number(bars), csv: source === "CSV" ? csv?.text : undefined, dataset_id: source === "DATASET" ? dsId : undefined,
    initial_capital: capital, volume_lots: lots, slippage: slip, ...specBody, ...sizingBody,
  });
  const parsedGrid: Record<string, number[]> = {};
  for (const [k, v] of Object.entries(grid)) {
    const vals = v.split(/[,،\s]+/).filter(Boolean).map(Number);
    if (vals.length && vals.every((x) => Number.isFinite(x))) parsedGrid[k] = vals;
  }
  const combos = Object.values(parsedGrid).reduce((a, v) => a * v.length, 1);
  const runWf = async () => {
    setWfBusy(true); setWfErr(null);
    try { setWf(await apiPost<WalkForwardResult>("/backtests/walk-forward", { ...baseBody(), save: false, grid: parsedGrid, folds: 4, min_trades: 10 }, 180000)); }
    catch (e) { setWfErr((e as Error).message); } finally { setWfBusy(false); }
  };
  const run = async () => {
    setRunning(true); setErr(null);
    try {
      const r = await apiPost<BacktestResult>("/backtests", {
        strategy_version_id: sid, symbol, timeframe: tf, data_source: source, bars: Number(bars), csv: source === "CSV" ? csv?.text : undefined, dataset_id: source === "DATASET" ? dsId : undefined,
        initial_capital: capital, volume_lots: lots, slippage: slip, ...specBody,
        oos_fraction: Number(oos) / 100, monte_carlo_runs: 1000, ...sizingBody,
      }, 120000);
      setRes(r); setTab("summary"); setRepro(null);
      toast({ kind: "success", title: L(`Backtest finished: ${r.metrics.total_trades} trades`, `بک‌تست انجام شد: ${r.metrics.total_trades} معامله`) });
    } catch (e) { setErr((e as Error).message); } finally { setRunning(false); }
  };

  const statRows = (s: Stats | undefined, label: string) => s && { label, ...s };
  const compare = res ? [statRows(res.metrics, L("All", "کل")), statRows(res.in_sample, L("In-sample", "داخل نمونه")), statRows(res.out_of_sample, L("Out-of-sample", "خارج نمونه"))].filter(Boolean) as (Stats & { label: string })[] : [];
  const m = res?.metrics;
  const tiles = useMemo(() => m ? [
    ["Total Trades", String(m.total_trades)], ["Win Rate", pct(m.win_rate)], ["Loss Rate", pct(m.loss_rate)], ["Net Profit", usd(m.net_profit)],
    ["Profit Factor", num(m.profit_factor)], ["Expectancy", usd(m.expectancy)], ["Max Drawdown", pct(m.max_drawdown)], ["Sharpe Ratio", num(m.sharpe_ratio)],
    ["Average Win", usd(m.average_win)], ["Average Loss", usd(m.average_loss)], ["Avg Duration", m.average_duration_bars == null ? "—" : `${m.average_duration_bars.toFixed(1)} bars`], ["OOS Profit Factor", num(res?.out_of_sample.profit_factor)],
  ] : [], [m, res]);

  return (
    <div>
      <PageHeader title={t("backtest")} demo={false} subtitle={L("Real engine, next-bar-open execution with spread, slippage and commission. Results are labelled with the data they ran on.", "موتور واقعی، اجرای «باز شدن کندل بعد» با اسپرد، لغزش و کمیسیون. هر نتیجه با منبع داده‌اش برچسب می‌خورد.")} />
      <div className="grid gap-3 xl:grid-cols-[360px_1fr]">
        <Card title={L("Configuration", "تنظیمات")}>
          <div className="grid gap-3">
            <Field label={L("Strategy", "استراتژی")}>{(id) => <select id={id} className={inputCls} value={sid} onChange={(e) => setSid(e.target.value)} disabled={!strategies.length}>
              {!strategies.length && <option value="">{be.status === "up" ? L("Loading…", "در حال بارگذاری…") : L("Backend offline", "Backend آفلاین")}</option>}
              {strategies.map((s) => <option key={s.id} value={s.version_id ?? ""}>{s.name} v{s.version}</option>)}
            </select>}</Field>
            <Segmented label={L("Data source", "منبع داده")} value={source} onChange={setSource} options={[{ value: "DEMO", label: L("DEMO synthetic", "نمایشی ساختگی") }, { value: "DATASET", label: L("Stored dataset", "دیتاست ذخیره‌شده") }, { value: "CSV", label: L("Inline CSV", "CSV موقت") }]} />
            {source === "DATASET" ? (
              <Field label={L("Dataset", "دیتاست")}>{(id) => <select id={id} className={inputCls} value={dsId} onChange={(e) => pickDataset(e.target.value)}>
                <option value="">{datasets.length ? L("Choose…", "انتخاب…") : L("No stored datasets", "دیتاستی ذخیره نشده")}</option>
                {datasets.map((d) => <option key={d.id} value={d.id}>{`[${d.data_class}] ${d.symbol} ${d.timeframe} · ${d.bar_count} bars · ${d.first_bar.slice(0, 10)}`}</option>)}</select>}</Field>
            ) : source === "CSV" ? (
              <Field label={L("Historical OHLC file", "فایل تاریخی OHLC")}>{(id) => <label htmlFor={id} className={`${inputCls} flex cursor-pointer items-center gap-2`}><FileUp size={15} /><span className="truncate">{csv?.name ?? L("Choose .csv…", "انتخاب ‎.csv…")}</span>
                <input id={id} type="file" accept=".csv,.txt" className="sr-only" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setCsv({ name: f.name, text: await f.text() }); }} /></label>}</Field>
            ) : (
              <div className="grid grid-cols-2 gap-3">
                <Field label={L("Instrument", "دارایی")}>{(id) => <select id={id} className={inputCls} value={symbol} onChange={(e) => setSymbol(e.target.value)}>{["XAUUSD", "IR-GOLD18", "IR-EMAMI"].map((s) => <option key={s}>{s}</option>)}</select>}</Field>
                <Field label={L("Bars", "تعداد کندل")}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="numeric" value={bars} onChange={(e) => setBars(e.target.value)} />}</Field>
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <Field label="Timeframe">{(id) => <select id={id} className={inputCls} value={tf} onChange={(e) => setTf(e.target.value as typeof tf)}>{TFS.map((x) => <option key={x}>{x}</option>)}</select>}</Field>
              <Field label={L("Out-of-sample %", "٪ خارج نمونه")}>{(id) => <input id={id} className={`${inputCls} num`} value={oos} onChange={(e) => setOos(e.target.value)} />}</Field>
              <Field label={L("Starting capital ($)", "سرمایه اولیه ($)")}>{(id) => <input id={id} className={`${inputCls} num`} value={capital} onChange={(e) => setCapital(e.target.value)} />}</Field>
              <Field label={L("Volume (lots)", "حجم (لات)")}>{(id) => <input id={id} className={`${inputCls} num`} value={lots} onChange={(e) => setLots(e.target.value)} />}</Field>
              {!useSaved && <Field label={L("Contract size (units/lot)", "اندازه قرارداد (واحد/لات)")}>{(id) => <input id={id} className={`${inputCls} num`} placeholder={L("from broker", "از بروکر")} value={contract} onChange={(e) => setContract(e.target.value)} />}</Field>}
              {!useSaved && <Field label={L("Spread (price)", "اسپرد (قیمت)")}>{(id) => <input id={id} className={`${inputCls} num`} value={spread} onChange={(e) => setSpread(e.target.value)} />}</Field>}
              <Field label={L("Slippage (price)", "لغزش (قیمت)")}>{(id) => <input id={id} className={`${inputCls} num`} value={slip} onChange={(e) => setSlip(e.target.value)} />}</Field>
              {!useSaved && <Field label={L("Commission / lot / side", "کمیسیون هر لات هر طرف")}>{(id) => <input id={id} className={`${inputCls} num`} value={comm} onChange={(e) => setComm(e.target.value)} />}</Field>}
            </div>
            <label className="flex items-center gap-2 text-[12.5px] text-fg-2"><input type="checkbox" checked={useSaved} onChange={(e) => setUseSaved(e.target.checked)} />{L(`Use my saved contract specification for ${symbol}`, `استفاده از مشخصات قرارداد ذخیره‌شده ${symbol}`)}</label>
            {useSaved && saved && <div className="flex flex-wrap items-center gap-2 text-[12px] text-fg-3"><Badge tone={saved.verification !== "UNVERIFIED" ? "pos" : "warn"}>{saved.verification}</Badge>
              <span dir="ltr" className="num">contract {saved.contract_size ?? "—"} · tick {saved.tick_size ?? "—"}/{saved.tick_value ?? "—"} · min {saved.min_volume ?? "—"} · step {saved.volume_step ?? "—"} · 1:{saved.leverage ?? "—"}</span></div>}
            <Segmented label={L("Position sizing", "تعیین حجم")} value={sizing} onChange={setSizing} options={[{ value: "fixed", label: L("Fixed lots", "لات ثابت") }, { value: "risk", label: L("% risk per trade", "٪ ریسک هر معامله") }]} />
            {sizing === "risk" && (
              <div className={`grid gap-3 ${useSaved ? "grid-cols-1" : "grid-cols-3"}`}>
                <Field label={L("Risk %", "٪ ریسک")}>{(id) => <input id={id} className={`${inputCls} num`} value={riskPct} onChange={(e) => setRiskPct(e.target.value)} />}</Field>
                {!useSaved && <Field label={L("Min lot", "حداقل لات")}>{(id) => <input id={id} className={`${inputCls} num`} value={minLot} onChange={(e) => setMinLot(e.target.value)} />}</Field>}
                {!useSaved && <Field label={L("Lot step", "گام لات")}>{(id) => <input id={id} className={`${inputCls} num`} value={lotStep} onChange={(e) => setLotStep(e.target.value)} />}</Field>}
              </div>
            )}
            <p className="text-[11.5px] text-fg-3">{L("Contract size is never assumed. In MT5: Market Watch → right-click symbol → Specification.", "اندازه قرارداد هرگز فرض نمی‌شود. در MT5: Market Watch ← راست‌کلیک روی نماد ← Specification.")}</p>
            <Button variant="primary" size="lg" icon={<Play size={16} />} disabledReason={running ? L("Running…", "در حال اجرا…") : blocker} onClick={run}>{running ? L("Running…", "در حال اجرا…") : L("Run backtest", "اجرای بک‌تست")}</Button>
            {err && <Notice tone="neg">{err}</Notice>}
          </div>
        </Card>
        <div className="grid min-w-0 content-start gap-3">
          {res && <div className="flex flex-wrap items-center gap-2">{res.is_demo ? <Badge tone="warn">DEMO DATA</Badge> : <Badge tone={CLASS_TONE[res.data_class ?? "UNDECLARED"]}>{res.data_class ?? "UNDECLARED"} DATA</Badge>}{res.contract_spec && <Badge tone={res.contract_spec.verification !== "UNVERIFIED" ? "pos" : "warn"}>{L("Contract spec", "مشخصات قرارداد")}: {res.contract_spec.verification}</Badge>}<span className="num text-[12px] text-fg-3">{res.bar_count} bars · {fmtDate(new Date(res.first_bar))} → {fmtDate(new Date(res.last_bar))}</span></div>}
          {res?.warnings.map((w) => <Notice key={w} tone="warn"><span dir="auto">{w}</span></Notice>)}
          {res?.reproducibility && (
            <Card title={L("Reproducibility", "تکرارپذیری")} actions={<Button size="sm" onClick={verifyRepro} disabledReason={!res.id ? L("Run was not saved.", "اجرا ذخیره نشده است.") : !res.reproducibility.reproducible_from_storage ? L("Inline CSV is not stored; import it as a dataset.", "CSV موقت ذخیره نمی‌شود؛ آن را به‌صورت دیتاست وارد کنید.") : reproBusy ? "…" : undefined}>{L("Re-run & compare", "اجرای مجدد و مقایسه")}</Button>}>
              <div dir="ltr" className="grid gap-1 font-mono text-[11.5px] text-fg-2">
                <div>engine {res.reproducibility.engine_version}</div><div>data   {res.reproducibility.data_sha256}</div>
                <div>config {res.reproducibility.config_sha256}</div><div>result {res.reproducibility.result_sha256}</div>
              </div>
              {repro && <div className="mt-2 flex flex-wrap gap-2"><Badge tone={repro.reproducible ? "pos" : "neg"}>{repro.reproducible ? L("REPRODUCED — identical result", "بازتولید شد — نتیجه یکسان") : L("NOT REPRODUCED", "بازتولید نشد")}</Badge>
                <Badge tone={repro.data_match ? "pos" : "neg"}>data {repro.data_match ? "=" : "≠"}</Badge><Badge tone={repro.result_match ? "pos" : "neg"}>result {repro.result_match ? "=" : "≠"}</Badge></div>}
            </Card>
          )}
          {!res && <Notice tone="gold">{L("Overfitting guard: results are reported with sample size, in/out-of-sample split and Monte Carlo drawdown. A high win rate alone is never treated as success.", "محافظ Overfitting: نتایج با حجم نمونه، تفکیک داخل/خارج نمونه و افت سرمایه مونت‌کارلو گزارش می‌شوند. نرخ برد بالا به‌تنهایی موفقیت نیست.")}</Notice>}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
            {(tiles.length ? tiles : ["Total Trades", "Win Rate", "Loss Rate", "Net Profit", "Profit Factor", "Expectancy", "Max Drawdown", "Sharpe Ratio", "Average Win", "Average Loss", "Avg Duration", "OOS Profit Factor"].map((k) => [k, "—"])).map(([k, v]) => (
              <div key={k} className="panel p-3"><div className="text-[11.5px] text-fg-3">{k}</div><div className={`num mt-1 text-[18px] ${v === "—" ? "text-fg-3" : "font-semibold"}`} style={{ textAlign: "start" }}>{v}</div></div>))}
          </div>
          <Card bodyClass="p-0">
            <div className="px-4 pt-1"><Tabs label="Results" value={tab} onChange={setTab} tabs={["summary", "equity", "drawdown", "monthly", "trades", "walkforward", "montecarlo"].map((v) => ({ value: v, label: { summary: L("IS vs OOS", "داخل/خارج نمونه"), equity: L("Equity curve", "منحنی سرمایه"), drawdown: "Drawdown", monthly: L("Monthly returns", "بازده ماهانه"), trades: L("Trade history", "تاریخچه معاملات"), walkforward: "Walk Forward", montecarlo: "Monte Carlo" }[v]! }))} /></div>
            {!res && tab !== "walkforward" ? <StateView kind="empty" title={L("No backtest has been run", "هنوز بک‌تستی اجرا نشده است")} body={L("Results appear here after a real run. Nothing is simulated or pre-filled.", "نتایج پس از اجرای واقعی اینجا نمایش داده می‌شوند. هیچ عددی از پیش پر نشده است.")} action={<FlaskConical size={18} className="text-fg-3" />} />
            : res && tab === "summary" ? (
              <DataTable caption="IS vs OOS" rowKey={(r) => r.label} rows={compare} columns={[
                { key: "l", header: "", render: (r) => <b>{r.label}</b> }, { key: "n", header: "Trades", num: true, render: (r) => r.total_trades },
                { key: "w", header: "Win rate", num: true, render: (r) => pct(r.win_rate) }, { key: "pf", header: "PF", num: true, render: (r) => num(r.profit_factor) },
                { key: "e", header: "Expectancy", num: true, render: (r) => num(r.expectancy) }, { key: "np", header: "Net", num: true, render: (r) => <span className={Number(r.net_profit) >= 0 ? "pos" : "neg"}>{num(r.net_profit)}</span> }]} />
            ) : res && tab === "equity" ? (
              <div className="p-3"><EChart ariaLabel="Equity curve" height={300} option={(c) => ({ grid: { left: 50, right: 12, top: 12, bottom: 28 }, tooltip: { trigger: "axis" },
                xAxis: { type: "category", data: res.equity_curve.map((p) => p.t.slice(0, 10)), ...baseAxis(c) }, yAxis: { scale: true, ...baseAxis(c) },
                series: [{ type: "line", showSymbol: false, data: res.equity_curve.map((p) => Number(p.equity)), lineStyle: { color: c.gold, width: 1.6 }, areaStyle: { color: c.gold + "22" } }] })} /></div>
            ) : res && tab === "drawdown" ? (
              <div className="p-3"><EChart ariaLabel="Drawdown" height={260} option={(c) => ({ grid: { left: 44, right: 12, top: 12, bottom: 28 }, tooltip: { trigger: "axis" },
                xAxis: { type: "category", data: res.drawdown_curve.map((p) => p.t.slice(0, 10)), ...baseAxis(c) }, yAxis: { inverse: true, ...baseAxis(c), axisLabel: { color: c.text, formatter: "{value}%" } },
                series: [{ type: "line", showSymbol: false, data: res.drawdown_curve.map((p) => +p.drawdown_pct.toFixed(2)), lineStyle: { color: c.neg, width: 1.2 }, areaStyle: { color: c.neg + "22" } }] })} /></div>
            ) : res && tab === "monthly" ? (
              <div className="p-3"><EChart ariaLabel="Monthly returns" height={260} option={(c) => ({ grid: { left: 40, right: 12, top: 12, bottom: 28 }, tooltip: { trigger: "axis" },
                xAxis: { type: "category", data: res.monthly_returns.map((r) => r.month), ...baseAxis(c) }, yAxis: { ...baseAxis(c), axisLabel: { color: c.text, formatter: "{value}%" } },
                series: [{ type: "bar", data: res.monthly_returns.map((r) => ({ value: +(r.return_pct ?? 0).toFixed(2), itemStyle: { color: (r.return_pct ?? 0) >= 0 ? c.pos : c.neg, borderRadius: 3 } })) }] })} /></div>
            ) : res && tab === "trades" ? (
              <DataTable caption="Backtest trades" pageSize={10} rowKey={(r) => r.entry_time + r.direction} rows={res.trades} columns={[
                { key: "et", header: L("Entry", "ورود"), sort: (r) => r.entry_time, render: (r) => <span className="num">{r.entry_time.slice(0, 16).replace("T", " ")}</span> },
                { key: "d", header: L("Side", "جهت"), render: (r) => <Badge tone={r.direction === "BUY" ? "pos" : "neg"}>{r.direction}</Badge> },
                { key: "ep", header: L("Entry px", "قیمت ورود"), num: true, render: (r) => num(r.entry_price) }, { key: "xp", header: L("Exit px", "قیمت خروج"), num: true, render: (r) => num(r.exit_price) },
                { key: "sl", header: "SL", num: true, render: (r) => num(r.stop_loss) }, { key: "why", header: L("Exit", "خروج"), render: (r) => <Badge>{r.exit_reason}</Badge> },
                { key: "seg", header: L("Segment", "بخش"), render: (r) => <Badge tone={r.segment === "OOS" ? "teal" : "neutral"}>{r.segment}</Badge> },
                { key: "p", header: "P&L", num: true, sort: (r) => Number(r.pnl), render: (r) => <span className={Number(r.pnl) >= 0 ? "pos" : "neg"}>{num(r.pnl)}</span> }]} />
            ) : tab === "walkforward" ? (
              <div className="grid min-w-0 gap-3 p-4 [&>*]:min-w-0">
                <p className="text-[12px] text-fg-3">{L("Enter values to try (comma-separated). The data is cut into 4 rolling windows: parameters are chosen on 3 segments and judged on the next, unseen one.", "مقادیر آزمایشی را با کاما وارد کنید. داده به ۴ پنجره غلتان تقسیم می‌شود: پارامتر روی ۳ بخش انتخاب و روی بخش بعدیِ دیده‌نشده سنجیده می‌شود.")}</p>
                <div className="grid gap-2 md:grid-cols-2">{paramPaths.map((p) => (
                  <Field key={p.path} label={`${p.path} (${L("now", "فعلی")} ${p.now})`}>{(id) => <input id={id} dir="ltr" className={`${inputCls} num`} placeholder={`${p.now}`} value={grid[p.path] ?? ""} onChange={(e) => setGrid({ ...grid, [p.path]: e.target.value })} />}</Field>))}</div>
                <div className="flex flex-wrap items-center gap-3">
                  <Button variant="primary" icon={<Play size={15} />} onClick={runWf} disabledReason={wfBusy ? L("Running…", "در حال اجرا…") : blocker ?? (!Object.keys(parsedGrid).length ? L("Enter at least one value list.", "حداقل یک فهرست مقدار وارد کنید.") : combos > 200 ? L("Over 200 combinations.", "بیش از ۲۰۰ ترکیب.") : undefined)}>{L("Run walk-forward", "اجرای Walk-forward")}</Button>
                  <span className="num text-[12px] text-fg-3">{Object.keys(parsedGrid).length ? `${combos} ${L("combinations × 4 folds", "ترکیب × ۴ پنجره")}` : ""}</span>
                </div>
                {wfErr && <Notice tone="neg">{wfErr}</Notice>}
                {wf && <>
                  {wf.warnings.map((w) => <Notice key={w} tone="warn"><span dir="auto">{w}</span></Notice>)}
                  <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{[
                    [L("Efficiency (OOS ÷ IS)", "کارایی (خارج ÷ داخل)"), wf.efficiency == null ? "—" : wf.efficiency.toFixed(2)],
                    [L("Unseen trades", "معاملات دیده‌نشده"), String(wf.oos_combined.total_trades)],
                    [L("Unseen profit factor", "PF دیده‌نشده"), num(wf.oos_combined.profit_factor)],
                    [L("Params stable?", "پارامتر پایدار؟"), wf.params_stable_across_folds ? L("yes", "بله") : L("no", "خیر")]].map(([k, v]) => <div key={k} className="rounded-[12px] bg-surface-2 p-3"><div className="text-[11.5px] text-fg-3">{k}</div><div className="num mt-1 text-[17px] font-semibold" style={{ textAlign: "start" }}>{v}</div></div>)}</div>
                  <div className="min-w-0 overflow-x-auto"><DataTable caption="Walk-forward folds" rowKey={(r) => String(r.fold)} rows={wf.folds} columns={[
                    { key: "f", header: "#", render: (r) => r.fold },
                    { key: "tw", header: L("Test window", "پنجره آزمون"), render: (r) => <span className="num">{r.test_window[0].slice(0, 10)} → {r.test_window[1].slice(0, 10)}</span> },
                    { key: "p", header: L("Chosen params", "پارامتر انتخابی"), render: (r) => <span dir="ltr" className="num text-[11.5px]">{r.best_params ? Object.entries(r.best_params).map(([k, v]) => `${k.split(".").slice(-2).join(".")}=${v}`).join(", ") : r.note}</span> },
                    { key: "is", header: L("Train score", "امتیاز آموزش"), num: true, render: (r) => num(r.train_score) },
                    { key: "n", header: L("Test trades", "معاملات آزمون"), num: true, render: (r) => r.result?.trades ?? "—" },
                    { key: "pf", header: L("Test PF", "PF آزمون"), num: true, render: (r) => num(r.result?.profit_factor) },
                    { key: "np", header: L("Test net", "خالص آزمون"), num: true, render: (r) => r.result ? <span className={Number(r.result.net_profit) >= 0 ? "pos" : "neg"}>{usd(r.result.net_profit)}</span> : "—" }]} /></div>
                </>}
              </div>
            ) : res?.monte_carlo ? (
              <div className="grid grid-cols-2 gap-3 p-4 md:grid-cols-3 xl:grid-cols-6">{[
                [L("Runs", "تعداد اجرا"), String(res.monte_carlo.runs)], [L("Median max DD", "میانه بیشینه افت"), pct(res.monte_carlo.max_drawdown_p50)],
                [L("95th pct max DD", "صدک ۹۵ افت"), pct(res.monte_carlo.max_drawdown_p95)], [L("5th pct final equity", "صدک ۵ سرمایه نهایی"), usd(res.monte_carlo.final_equity_p5)],
                [L("Probability of loss", "احتمال زیان"), pct(res.monte_carlo.probability_of_loss)], [L("Probability of ruin", "احتمال نابودی حساب"), pct(res.monte_carlo.probability_of_ruin)]].map(([k, v]) => <div key={k} className="rounded-[12px] bg-surface-2 p-3"><div className="text-[11.5px] text-fg-3">{k}</div><div className="num mt-1 text-[17px] font-semibold" style={{ textAlign: "start" }}>{v}</div></div>)}
                <p className="col-span-full text-[11.5px] text-fg-3">{L("Trade order reshuffled 1,000 times; shows how bad the path could have been with the same trades.", "ترتیب معاملات ۱۰۰۰ بار جابه‌جا شده؛ نشان می‌دهد با همین معاملات مسیر چقدر می‌توانست بدتر باشد.")}</p></div>
            ) : <StateView kind="empty" title={L("Too few trades for Monte Carlo (needs ≥ 10)", "تعداد معاملات برای مونت‌کارلو کم است (حداقل ۱۰)")} />}
          </Card>
        </div>
      </div>
    </div>
  );
}
