import { useState } from "react";
import { useI18n } from "@/i18n";
import { Badge, Card, DataTable, Notice, PageHeader, Segmented, Tabs } from "@/design-system/ui";
import { EChart, baseAxis } from "@/design-system/chart";
import { calendar, news } from "@/mocks/data";

export default function News() {
  const { L, t, fmtDate, lang } = useI18n();
  const [tab, setTab] = useState("calendar");
  const [impact, setImpact] = useState("all");
  const [mkt, setMkt] = useState("all");
  const ev = calendar.filter((e) => impact === "all" || e.impact === impact);
  return (
    <div>
      <PageHeader title={t("news")} subtitle={L("Every item shows its source. Sample items are labelled DEMO.", "منبع هر خبر مشخص است. موارد نمونه برچسب نمایشی دارند.")} />
      <div className="mb-3"><Tabs label="News" value={tab} onChange={setTab} tabs={[{ value: "calendar", label: L("Economic Calendar", "تقویم اقتصادی") }, { value: "news", label: L("Gold & Iran news", "اخبار طلا و ایران") }, { value: "macro", label: "DXY & Yields" }]} /></div>
      {tab === "calendar" && (
        <Card demo title={L("Upcoming events", "رویدادهای پیش‌رو")} actions={<Segmented label="Impact" size="sm" value={impact} onChange={setImpact} options={[{ value: "all", label: L("All", "همه") }, { value: "high", label: L("High", "بالا") }, { value: "medium", label: L("Medium", "متوسط") }]} />} bodyClass="p-0">
          <DataTable caption="Economic calendar" rowKey={(r) => r.id} rows={ev} columns={[
            { key: "t", header: L("Time", "زمان"), sort: (r) => r.at, render: (r) => <span className="num">{fmtDate(r.at)}</span> },
            { key: "e", header: L("Event", "رویداد"), render: (r) => <b>{r.event}</b> }, { key: "c", header: L("Country", "کشور"), render: (r) => r.country }, { key: "cc", header: L("Currency", "ارز"), render: (r) => r.ccy },
            { key: "i", header: L("Importance", "اهمیت"), render: (r) => <Badge tone={r.impact === "high" ? "neg" : "warn"}>{r.impact}</Badge> },
            { key: "f", header: L("Forecast", "پیش‌بینی"), num: true, render: (r) => r.forecast }, { key: "p", header: L("Previous", "قبلی"), num: true, render: (r) => r.previous },
            { key: "a", header: L("Actual", "واقعی"), num: true, render: (r) => r.actual ?? "—" }, { key: "s", header: L("Source", "منبع"), render: () => <Badge tone="warn">DEMO</Badge> },
            { key: "ai", header: L("AI summary", "خلاصه AI"), render: () => <span className="text-fg-3">{L("Phase 1", "فاز یک")}</span> },
          ]} />
        </Card>
      )}
      {tab === "news" && (
        <Card demo title={L("Headlines", "تیترها")} actions={<Segmented label="Market" size="sm" value={mkt} onChange={setMkt} options={[{ value: "all", label: L("All", "همه") }, { value: "global", label: L("Global", "جهانی") }, { value: "iran", label: L("Iran", "ایران") }]} />}>
          <ul className="divide-y divide-line">
            {news.filter((n) => mkt === "all" || n.market === mkt).map((n) => (
              <li key={n.id} className="flex items-start justify-between gap-3 py-3">
                <div><div className="text-[13.5px] font-medium">{n.title[lang]}</div><div className="mt-0.5 text-[11.5px] text-fg-3">{n.source} · <span className="num">{fmtDate(n.at)}</span></div></div>
                <Badge tone={n.sentiment === "bullish" ? "pos" : n.sentiment === "bearish" ? "neg" : "neutral"}>{n.sentiment}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {tab === "macro" && (
        <div className="grid gap-3 lg:grid-cols-2">
          {[["DXY", 104.6, 0.3], ["US10Y %", 4.24, 0.04]].map(([n, base, vol]) => (
            <Card key={n as string} title={n as string} demo>
              <EChart ariaLabel={`${n} demo series`} height={220} option={(c) => { let v = base as number; const d = Array.from({ length: 60 }, () => (v += (Math.sin(v * 13) * (vol as number)) / 3)); return {
                grid: { left: 40, right: 10, top: 10, bottom: 24 }, xAxis: { type: "category", data: d.map((_, i) => i), show: false }, yAxis: { scale: true, ...baseAxis(c) },
                series: [{ type: "line", data: d.map((x) => +x.toFixed(2)), showSymbol: false, lineStyle: { color: c.teal } }] }; }} />
            </Card>
          ))}
          <div className="lg:col-span-2"><Notice>{L("Gold typically has an inverse relationship with the dollar index and real yields; the live correlation panel is a Phase 1 feature.", "طلا معمولاً با شاخص دلار و بازده واقعی رابطه معکوس دارد؛ پنل همبستگی زنده در فاز یک می‌آید.")}</Notice></div>
        </div>
      )}
    </div>
  );
}
