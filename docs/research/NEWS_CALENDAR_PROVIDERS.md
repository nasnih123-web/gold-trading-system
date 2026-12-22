# Economic Calendar & News Providers — Gold Trading System (GTS)

> **خلاصهٔ فارسی:** برای تقویم اقتصادی مرتبط با طلا (FOMC، CPI، PCE، NFP و …) منابع رسمی آمریکا (فدرال رزرو، BLS، BEA) رایگان هستند و فایل تقویم ICS یا JSON ماشین‌خوان دارند؛ اما «پیش‌بینی/اجماع بازار» (consensus) را نمی‌دهند. APIهای تجاری تقویم (Trading Economics، FMP، Finnhub) پولی‌اند و برای نمایش به کاربران دیگر مجوز جداگانه می‌خواهند. FRED رایگان است ولی شرط اعلام عدم تأیید و رعایت تحریم دارد (کاربر مقیم کشور تحریم‌شده را صراحتاً مستثنا می‌کند). برای اخبار اقتصادی ایران، خبرگزاری‌هایی مثل ایرنا، ایسنا، اقتصاد آنلاین و دنیای اقتصاد فید RSS دارند؛ فید ایرنا صراحتاً «نقل مطالب با ذکر منبع» را مجاز می‌داند. هیچ گزینه‌ای انتخاب نشده است.

Pages fetched **2026-12-22** unless marked "excerpt only".

---

## 1. Official (primary-source) release schedules — free

| Source | What it gives | Machine-readable | Terms / attribution | Notes |
|---|---|---|---|---|
| **Federal Reserve – FOMC calendar** | 2026 meetings (Jan 27-28, Mar 17-18, Apr 28-29, Jun 16-17, Jul 28-29, Sep 15-16, Oct 27-28, Dec 8-9) and **2027 tentative** (Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9, Jul 27-28, Sep 14-15, Oct 26-27, Nov 16-17); statements, minutes release dates (3 weeks after decision) | HTML page; Fed offers RSS feeds (https://www.federalreserve.gov/feeds/feeds.htm, not opened) | US Government site; reuse terms not read this run | https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm |
| **BLS release calendar** | CPI, Employment Situation (NFP), PPI, JOLTS, ECI, import/export prices; all times **Eastern** | **ICS feed**: https://www.bls.gov/schedule/news_release/bls.ics | US federal works are generally public domain (general knowledge; BLS copyright page not opened) | https://www.bls.gov/schedule/news_release/ |
| **BEA release schedule** | PCE / Personal Income and Outlays, GDP | **ICS**: https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics ; **JSON**: https://apps.bea.gov/API/signup/release_dates.json | As above (unverified) | https://www.bea.gov/news/schedule |
| **FRED API** (St. Louis Fed) | Historical/actual values of macro series (CPI, PCE, payrolls, yields, DXY-like broad dollar indexes); release dates | REST API, free key | **Must display**: "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis." Apps for other users must link FRED API Terms and bind users to them. Third-party-owned series may need owner permission beyond personal use. **User "represents and warrants that you are not located in, under the control of, or a national or resident of any restricted country"** — directly relevant for an Iran-resident developer/users. | https://fred.stlouisfed.org/docs/api/terms_of_use.html |

Limitation: official sources give **schedule + actual values**, not market **consensus/forecast** figures. Consensus normally comes from a commercial vendor.

---

## 2. Commercial economic-calendar APIs

| Provider | Calendar access & price | Limits | Consensus/forecast | Licence / redistribution | Source |
|---|---|---|---|---|---|
| **Trading Economics** | Standard $199/mo, Professional $399/mo; multiple secondary sources (Dec 2026) say the **Calendar API and live streaming are Enterprise-only (custom price)** | Standard 500 req/mo; Pro 5,000; trial users 100 requests / 100k data points | Yes (consensus + TEForecast + importance) per their calendar page | Redistribution/white-label = Enterprise. Trial fee non-refundable. | https://tradingeconomics.com/api/pricing.aspx (excerpt), https://tradingeconomics.com/api/calendar.aspx (excerpt), https://stockmarketstack.com/tools/trading-economics (excerpt) — **Enterprise-only calendar claim is secondary; verify on vendor page** |
| **Financial Modeling Prep (FMP)** | "Economic Data Releases Calendar": Basic (free) **not included**; Starter $29/mo ($19 yearly) range ≤1 year; Premium $69/mo ($49 yearly) & Ultimate $139/mo full | Basic 250/day; Starter 300/min; Premium 750/min; Ultimate 3,000/min; bandwidth caps 500 MB–150 GB / 30 days | Not checked | "Displaying or redistributing data sourced from FMP requires a specific Data Display and Licensing Agreement." Personal vs Commercial price tabs exist. | https://site.financialmodelingprep.com/developer/docs/pricing (fetched) |
| **Finnhub** | Economic Calendar row appears in comparison; the All-in-One plan is $3,500/mo (annual). A secondary source lists an "Economic-1 $50/mo billed quarterly" add-on — **unverified**. | Free 60/min | Not checked | Both plans "Personal Use" | https://finnhub.io/pricing ; https://helious.io/blog/best-economic-calendar-apis (excerpt) |
| **Others seen (excerpt only, unverified)** | FXMacroData ($50/mo individual; free USD-only tier), Helious (US macro, free key / $14.99–39.99), EODHD (€59.99), OHLC.dev, Fin2Dev | — | varies | — | kevinmeneses.com/en/articles/best-economic-calendar-apis; helious.io (excerpts) |
| **Forex Factory** | No official API; "free, unofficial feed" per one review | — | Yes on site | Scraping/unofficial feed terms **not verified** — treat as not licensed | excerpt only |

---

## 3. News APIs (gold / macro headlines)

| Provider | Price | Limits | Licence notes | Source |
|---|---|---|---|---|
| **NewsAPI.org** | Developer $0; Business $449/mo; Advanced $1,749/mo | Dev: 100 req/day, 24-h delay, 1-month search, **development only — not allowed in staging/production, even internally**; Business 250k/mo | Full article text not provided (titles/snippets + URL) | https://newsapi.org/pricing |
| **Marketaux** | Free $0 (25 req/day, 3 articles/request); Basic $29/mo (2,500/day); Standard $49; Pro $99; Pro 50K $199 | as stated | Terms/attribution **not checked** | https://www.marketaux.com/pricing |
| **FMP** | Starter+ includes "Financial Market News" | per plan | Display/redistribution needs separate agreement | FMP pricing (above) |
| **Massive partner data (Benzinga news)** | $99/mo per dataset | — | Individual-use plans are personal only | https://massive.com/pricing |
| **Trading Economics** | News & alerts via API on Professional | 5,000 req/mo | Enterprise for distribution | excerpt only |

---

## 4. Iranian economy news (legitimate feeds)

No dedicated, documented Iranian economic-news **API** was found. Publishers do offer **RSS**, which is the publisher-sanctioned machine feed:

| Outlet | Feed | Stated reuse terms | Source |
|---|---|---|---|
| **IRNA** (state news agency) | Economy: https://www.irna.ir/rss/tp/20 ; macro: /rss/tp/27 ; banking: /rss/tp/26 | RSS `<copyright>` field: **"نقل مطالب با ذکر منبع بلامانع است"** (reproduction permitted with source attribution) | https://www.irna.ir/rss-help ; feed sample https://www.irna.ir/rss?tp=20 (excerpts) |
| **ISNA** | Economy: https://www.isna.ir/rss/tp/34 ; macro /rss/tp/68 ; market /rss/tp/353 | Site footer "All rights reserved" — reuse beyond headline+link **unverified** | https://www.isna.ir/rss-help (excerpt) |
| **Eghtesad Online** | All news https://eghtesadonline.com/fa/updates/allnews ; prices /fa/updates/5 ; economy /fa/updates/8 | Not checked | https://www.eghtesadonline.com/fa/rss (excerpt) |
| **Donya-e-Eqtesad** | https://donya-e-eqtesad.com/feeds/ | Not checked | via feeder.co (excerpt) |
| **Irasin** | Gold & FX: https://irasin.ir/rss/tp/77 | Not checked | https://www.irasin.ir/rss-help (excerpt) |

Common-practice (not legal advice): show headline + short summary + link back + source name; do not republish full articles unless the publisher's terms allow it.

---

## 5. Attribution checklist (from the terms that were read)
- FRED: mandatory non-endorsement notice; pass-through of FRED terms to app users; restricted-country representation.
- FMP: no display/redistribution without separate agreement.
- Twelve Data / Massive (market data, see other file): personal-use plans cannot be shown to other users.
- IRNA RSS: attribute the source.

## 6. What I could not verify
1. Trading Economics' Enterprise-only status of the Calendar API (from secondary sources).
2. Finnhub economic-calendar plan and price below $3,500/mo.
3. Reuse terms for ISNA, Eghtesad Online, Donya-e-Eqtesad, Irasin feeds; Fed/BLS/BEA explicit copyright pages.
4. Whether any commercial calendar vendor accepts customers resident in Iran.
