import { useState } from "react";
import { useI18n } from "@/i18n";
import { Card, Notice, PageHeader, StateView, Tabs } from "@/design-system/ui";

/** No news/calendar provider is configured in this build: honest empty states instead of sample headlines (KNOWN_ISSUES #7). */
export default function News() {
  const { L, t } = useI18n();
  const [tab, setTab] = useState("calendar");
  const body = L("No economic-calendar or news provider is configured. Items will show their source and time once one is added; nothing is invented meanwhile.", "هیچ منبع تقویم اقتصادی یا خبر پیکربندی نشده است. پس از افزودن، هر مورد با منبع و زمانش نمایش داده می‌شود؛ تا آن زمان چیزی ساختگی نمایش داده نمی‌شود.");
  return (
    <div>
      <PageHeader demo={false} title={t("news")} subtitle={L("Every item will show its source. CPI, NFP, FOMC, rate decisions, DXY and yields are planned inputs.", "منبع هر خبر مشخص خواهد بود. CPI، NFP، FOMC، تصمیمات نرخ بهره، شاخص دلار و بازده اوراق ورودی‌های برنامه‌ریزی‌شده‌اند.")} />
      <div className="mb-3"><Tabs label="News" value={tab} onChange={setTab} tabs={[{ value: "calendar", label: L("Economic Calendar", "تقویم اقتصادی") }, { value: "news", label: L("Gold & Iran news", "اخبار طلا و ایران") }, { value: "macro", label: "DXY & Yields" }]} /></div>
      <Card title={tab === "calendar" ? L("Upcoming events", "رویدادهای پیش‌رو") : tab === "news" ? L("Headlines", "تیترها") : "DXY & US10Y"}>
        <StateView kind="disconnected" title={t("notConfigured")} body={body} />
      </Card>
      <div className="mt-3"><Notice>{L("Planned columns: Event, Country, Currency, Time, Forecast, Previous, Actual, Importance, Source, AI summary (with model name). AI summaries will never feed the order path.", "ستون‌های برنامه‌ریزی‌شده: رویداد، کشور، ارز، زمان، پیش‌بینی، قبلی، واقعی، اهمیت، منبع، خلاصه AI (با نام مدل). خلاصه AI هرگز وارد مسیر سفارش نمی‌شود.")}</Notice></div>
    </div>
  );
}
