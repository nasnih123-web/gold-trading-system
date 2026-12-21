import { useState } from "react";
import { FlaskConical, Play } from "lucide-react";
import { useI18n } from "@/i18n";
import { Button, Card, Field, Notice, PageHeader, StateView, Tabs, inputCls } from "@/design-system/ui";
import { instruments, strategies } from "@/mocks/data";

const METRICS = ["Total Trades", "Win Rate", "Loss Rate", "Net Profit", "Profit Factor", "Expectancy", "Max Drawdown", "Sharpe Ratio", "Average Win", "Average Loss", "Average Duration", "OOS Performance"];

export default function Backtest() {
  const { L, t } = useI18n();
  const [tab, setTab] = useState("summary");
  return (
    <div>
      <PageHeader title={t("backtest")} demo={false} subtitle={L("No result is ever shown unless it was produced by a real backtest run.", "هیچ نتیجه‌ای نمایش داده نمی‌شود مگر اینکه از اجرای واقعی بک‌تست به دست آمده باشد.")} />
      <div className="grid gap-3 xl:grid-cols-[360px_1fr]">
        <Card title={L("Configuration", "تنظیمات")}>
          <div className="grid gap-3">
            <Field label={L("Strategy", "استراتژی")}>{(id) => <select id={id} className={inputCls}>{strategies.map((s) => <option key={s.id}>{s.name} v{s.version}</option>)}</select>}</Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label={L("Instrument", "دارایی")}>{(id) => <select id={id} className={inputCls}>{instruments.map((i) => <option key={i.symbol}>{i.symbol}</option>)}</select>}</Field>
              <Field label="Timeframe">{(id) => <select id={id} className={inputCls}>{["M1", "M5", "M15", "M30", "H1", "H4", "D1"].map((x) => <option key={x}>{x}</option>)}</select>}</Field>
              <Field label={L("From", "از")}>{(id) => <input id={id} type="date" defaultValue="2024-01-01" className={inputCls} />}</Field>
              <Field label={L("To", "تا")}>{(id) => <input id={id} type="date" defaultValue="2026-11-30" className={inputCls} />}</Field>
              <Field label={L("Starting capital", "سرمایه اولیه")}>{(id) => <input id={id} className={`${inputCls} num`} defaultValue="100" />}</Field>
              <Field label={L("Commission / lot", "کمیسیون هر لات")}>{(id) => <input id={id} className={`${inputCls} num`} defaultValue="7.00" />}</Field>
              <Field label={L("Spread (points)", "اسپرد (پوینت)")}>{(id) => <input id={id} className={`${inputCls} num`} defaultValue="25" />}</Field>
              <Field label={L("Slippage (points)", "لغزش (پوینت)")}>{(id) => <input id={id} className={`${inputCls} num`} defaultValue="5" />}</Field>
            </div>
            <Field label={L("Execution model", "مدل اجرا")}>{(id) => <select id={id} className={inputCls}><option>Next bar open</option><option>Intrabar (OHLC path)</option><option>Tick replay</option></select>}</Field>
            <Field label={L("Data", "داده")}>{(id) => <select id={id} className={inputCls}><option>Candle data</option><option>Tick data</option></select>}</Field>
            <Field label={L("Validation", "اعتبارسنجی")}>{(id) => <select id={id} className={inputCls}><option>In-sample 70% / OOS 30%</option><option>Walk-forward (6 folds)</option><option>Monte Carlo (1,000 runs)</option></select>}</Field>
            <Button variant="primary" size="lg" icon={<Play size={16} />} disabledReason={L("The backtest engine and historical data arrive in Phase 1.", "موتور بک‌تست و داده تاریخی در فاز یک اضافه می‌شود.")}>{L("Run backtest", "اجرای بک‌تست")}</Button>
          </div>
        </Card>
        <div className="grid content-start gap-3">
          <Notice tone="gold">{L("Overfitting guard: results will be reported with sample size, out-of-sample performance and walk-forward stability. A high win rate alone is never treated as success.", "محافظ Overfitting: نتایج همراه با حجم نمونه، عملکرد خارج از نمونه و پایداری Walk-forward گزارش می‌شوند. نرخ برد بالا به‌تنهایی موفقیت محسوب نمی‌شود.")}</Notice>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
            {METRICS.map((m) => <div key={m} className="panel p-3"><div className="text-[11.5px] text-fg-3">{m}</div><div className="mt-1 text-[18px] text-fg-3">—</div></div>)}
          </div>
          <Card bodyClass="p-0">
            <div className="px-4 pt-1"><Tabs label="Results" value={tab} onChange={setTab} tabs={["summary", "equity", "drawdown", "monthly", "trades", "walkforward", "montecarlo", "oos"].map((v) => ({ value: v, label: { summary: L("Summary", "خلاصه"), equity: L("Equity curve", "منحنی سرمایه"), drawdown: "Drawdown", monthly: L("Monthly returns", "بازده ماهانه"), trades: L("Trade history", "تاریخچه معاملات"), walkforward: "Walk Forward", montecarlo: "Monte Carlo", oos: "Out-of-Sample" }[v]! }))} /></div>
            <StateView kind="empty" title={L("No backtest has been run", "هنوز بک‌تستی اجرا نشده است")} body={L("Results will appear here after a real run. Nothing is simulated or pre-filled.", "نتایج پس از اجرای واقعی اینجا نمایش داده می‌شوند. هیچ عددی شبیه‌سازی یا از پیش پر نشده است.")} action={<FlaskConical size={18} className="text-fg-3" />} />
          </Card>
        </div>
      </div>
    </div>
  );
}
