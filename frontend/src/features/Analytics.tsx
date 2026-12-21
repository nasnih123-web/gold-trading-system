import { useState } from "react";
import { FileDown } from "lucide-react";
import { useI18n } from "@/i18n";
import { Card, FutureButton, PageHeader, Segmented, Stat, Notice } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { trades } from "@/mocks/data";

export default function Analytics() {
  const { L, t, fmtNum } = useI18n();
  const [by, setBy] = useState("overall");
  const pnl = trades.map((x) => x.pnl);
  const wins = pnl.filter((x) => x > 0), losses = pnl.filter((x) => x < 0);
  const pf = wins.reduce((a, b) => a + b, 0) / Math.abs(losses.reduce((a, b) => a + b, 0));
  const exp = pnl.reduce((a, b) => a + b, 0) / pnl.length;
  return (
    <div>
      <PageHeader title={t("analytics")} subtitle={L("Metrics below are computed from DEMO trades using the same formulas as backend/app/modules/analytics/metrics.py.", "شاخص‌ها از معاملات نمایشی و با همان فرمول‌های ماژول Analytics در Backend محاسبه شده‌اند.")}
        actions={<><Segmented label="Group by" size="sm" value={by} onChange={setBy} options={[{ value: "overall", label: L("Overall", "کلی") }, { value: "strategy", label: L("Strategy", "استراتژی") }, { value: "asset", label: L("Asset", "دارایی") }, { value: "account", label: L("Account", "حساب") }]} />
          <FutureButton icon={<FileDown size={15} />}>CSV</FutureButton><FutureButton icon={<FileDown size={15} />}>PDF</FutureButton></>} />
      <div className="mb-3"><Notice tone="warn">{L(`Sample size: ${trades.length} demo trades. Below ~100 trades no metric is statistically meaningful.`, `حجم نمونه: ${trades.length} معامله نمایشی. زیر حدود ۱۰۰ معامله هیچ شاخصی از نظر آماری معنادار نیست.`)}</Notice></div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
        <Stat label={L("Win rate", "نرخ برد")} value={`${fmtNum((wins.length / pnl.length) * 100, 1)}%`} />
        <Stat label="Profit Factor" value={fmtNum(pf)} />
        <Stat label="Expectancy" value={`$${fmtNum(exp)}`} />
        <Stat label={L("Max drawdown", "بیشینه افت")} value="6.8%" tone="neg" />
        <Stat label={L("Risk exposure", "ریسک باز")} value="1.9%" />
        <Stat label={L("Trades", "معاملات")} value={String(pnl.length)} />
      </div>
      <div className="mt-3 grid gap-3 lg:grid-cols-2">
        <Card title={L("Weekly P&L", "سود/زیان هفتگی")} demo>
          <EChart ariaLabel="Weekly pnl demo" height={230} option={(c) => ({ grid: { left: 36, right: 8, top: 10, bottom: 24 }, xAxis: { type: "category", data: ["W45", "W46", "W47", "W48", "W49", "W50", "W51"], ...baseAxis(c) }, yAxis: { ...baseAxis(c) },
            series: [{ type: "bar", data: [1.1, -0.6, 2.3, 0.4, -1.2, 1.9, 0.8].map((v) => ({ value: v, itemStyle: { color: v >= 0 ? c.pos : c.neg, borderRadius: 3 } })) }] })} />
        </Card>
        <Card title={L("Trading hours analysis (UTC)", "تحلیل ساعات معامله (UTC)")} demo>
          <EChart ariaLabel="Trading hours heatmap demo" height={230} option={(c) => ({ grid: { left: 40, right: 10, top: 10, bottom: 40 },
            xAxis: { type: "category", data: Array.from({ length: 24 }, (_, i) => i), ...baseAxis(c) }, yAxis: { type: "category", data: ["Mon", "Tue", "Wed", "Thu", "Fri"], ...baseAxis(c) },
            visualMap: { min: -2, max: 2, show: false, inRange: { color: [c.neg, c.surface, c.pos] } },
            series: [{ type: "heatmap", data: Array.from({ length: 120 }, (_, k) => [k % 24, Math.floor(k / 24), +(Math.sin(k * 1.7) * (k % 24 > 6 && k % 24 < 17 ? 2 : 0.4)).toFixed(2)]) }] })} />
        </Card>
      </div>
    </div>
  );
}
