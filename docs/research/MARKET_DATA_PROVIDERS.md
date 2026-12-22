# Market Data Providers — Gold Trading System (GTS)

> **خلاصهٔ فارسی:** این سند منابع دادهٔ قیمت جهانی (XAUUSD، XAGUSD، DXY) و بازار ایران (طلای ۱۸ و ۲۴ عیار، مظنه/مثقال، سکه‌ها، دلار آزاد) را مقایسه می‌کند. نکتهٔ اصلی: (۱) تقریباً همهٔ ارائه‌دهندگان جهانی پلن رایگان/ارزان را فقط برای «استفادهٔ شخصی» مجاز می‌دانند و نمایش داده به کاربران دیگر (اپ چندکاربره یا تجاری) پلن «Business» گران‌تر می‌خواهد؛ (۲) شرکت‌های آمریکایی و بسیاری از غیرآمریکایی‌ها به‌خاطر تحریم و شرط‌های صادرات، برای کاربر مقیم ایران ریسک حقوقی و عملاً مشکل پرداخت دارند؛ (۳) در بازار ایران، «نوسان» API رسمی با پلن رایگان ۱۲۰ درخواست در ماه دارد، TGJU وب‌سرویس پولی دارد ولی قوانین سایتش کپی/استفاده از قیمت‌ها را بدون موافقت کتبی ممنوع می‌کند (یعنی اسکرپ ممنوع)، و BrsApi در مهر ۱۴۰۵ سرویس طلا و ارز خود را به دلیل «حساسیت‌های حقوقی و قضایی» متوقف کرد. هیچ گزینه‌ای برای مالک انتخاب نشده است؛ تصمیم با خود اوست.

All pages below were fetched on **2026-12-22** unless marked otherwise. "Excerpt only" = seen in a search result snippet, page not opened — treat as unverified.

---

## 0. Cross-cutting facts that affect every option

| Topic | Finding | Source |
|---|---|---|
| Personal vs commercial licence | Most providers license free/cheap plans for the subscriber's *own* use only. Showing data to other users of an app (multi-user GTS, customers, public site) needs a business/redistribution plan. | Twelve Data pricing & terms; Massive KB; FMP pricing (see rows below) |
| US sanctions (OFAC ITSR, 31 CFR 560) | US persons may not provide services to persons in Iran unless authorised. General licence D-2 (now 31 CFR 560.540) authorises *communications-related* software/services (messaging, social media, cloud in support of these, etc.). It does **not** name financial market-data subscriptions. Whether a paid market-data feed to an Iran resident is covered is **not established** by anything I found — treat as *not covered* unless a lawyer says otherwise. | Federal Register GL D-2: https://www.federalregister.gov/documents/2022/10/13/2022-22233/publication-of-iranian-transactions-and-sanctions-regulations-web-general-license-d-2 ; OFAC FAQ 1110: https://ofac.treasury.gov/faqs/1110 |
| Payment | Paid plans are almost all card/PayPal (Twelve Data, Alpha Vantage, metals-api, DigitalOcean etc.). Iranian-issued cards do not work on international processors (general knowledge; not re-verified this run). Navasan and AlanChand accept USDT. | Provider pricing pages |
| Iran's own legal climate for publishing gold/FX prices | BrsApi stopped its gold & currency APIs (notice dated 1405/07/19 ≈ 2026-10-11) citing "legal requirements and restrictions of the country and legal/judicial sensitivities related to publishing this information", and banned any public display of data from those APIs. This is a real risk signal for any app that *redistributes* Iranian FX/gold prices publicly. | https://brsapi.ir/api-stop-gold-currency-1405 |

---

## 1. Global: XAUUSD / XAGUSD / DXY

### 1a. Comparison table

| Provider (HQ) | Price (entry → mid) | Rate limits | Real-time vs delayed | Symbol coverage relevant to GTS | Docs | Licence / commercial / redistribution | Iran / sanctions relevance | API key |
|---|---|---|---|---|---|---|---|---|
| **Twelve Data** (Singapore) | Basic $0; Grow $29–79/mo; Pro $99–229/mo; Ultra $329–999/mo (monthly billing) | Basic 8 credits/min, 800/day; Grow 55–377/min; Pro 610–1,597/min + WS 500–1,500 | Basic: "real-time forex"; WS only trial on Basic/Grow | Forex market data on all plans; **Commodities market data = No on Basic, Yes from Grow**. Whether XAU/USD is served as forex (Basic) or commodity (Grow+) — **unverified**. DXY not confirmed. | Good (docs + md pricing for agents) | Individual plans = personal/internal use only; "Basic is not licensed for commercial use"; showing data to users of your app needs a Business plan (https://twelvedata.com/pricing-business, not opened). Terms §2.3(l) forbid Free Tier commercial use; redistribution only with add-on/agreement. | Terms §13.3: "shall not export or transfer the Platform or Data to prohibited countries". Singapore entity; whether Iran is "prohibited" under its reading is **unverified**. Card/PayPal only. | Yes |
| **Massive** (formerly Polygon.io, US) | Currencies Basic $0 (EOD); Currencies Starter $49/mo (individual); Currencies Business $999/mo | Starter: "Unlimited API calls"; up to 3 concurrent WS (secondary source) | Starter: real-time + WebSocket quotes | Forex ~1,200 pairs; "gold and silver are in here too, quoted as currency pairs" | Good | Individual plans: "solely for your own personal, non-business and non-commercial use … does not permit you to … develop or provide a service or application to other users". Anyone else seeing the data → Business plan. | US company → OFAC applies (inference). | Yes |
| **OANDA v20 REST** (broker API) | Free with an OANDA v20 account (live or demo/practice) | REST 120 req/s per IP; streaming limit stated (20 active streams per developer guide excerpt) | Real-time broker quotes (bid/ask) | OANDA CFD/FX instruments incl. XAU_USD, XAG_USD (instrument names not re-verified this run) | Good, official | Personal access token after agreeing to API licence; data is the broker's own pricing for your account — redistribution terms **not checked**. | Requires an account at an OANDA division; v20 not available at OANDA Global Markets/TMS per intro page wording. **Whether Iran residents can open any OANDA account — unverified (likely not, see BROKER_OPTIONS.md).** | Personal token |
| **Finnhub** | Free $0; All-in-One $3,500/mo (annual) | Free 60 calls/min | Free plan: US-focused; forex on free tier **unverified** | Has forex/economic endpoints; XAU coverage **unverified** | Good | Both plans marked "Personal Use. Terms apply". | HQ/sanctions clause **not checked** (believed US — unverified). | Yes |
| **Alpha Vantage** (US, believed) | Free 25 req/day; Premium $49.99–249.99/mo (75–1,200 req/min) | as stated | Premium mentions realtime/15-min delayed **US equities**; FX/metals real-time status **unverified** | FX endpoints exist; gold/silver spot endpoint **unverified** | Good | Commercial/redistribution terms **not checked** | US → OFAC (inference). Card only. | Yes |
| **metals-api** (Zyla Labs) | Copper $19.99 → Rhodium $999/mo; 50 one-time trial calls | 2,500–5,000,000 calls/mo; 60–240 req/min | **Updates every 10 min (Copper/Bronze) or 60 s (Silver+)**; WS only Platinum+ | XAU, XAG etc. vs any base currency; LBMA history Silver+ | OK | Terms page not opened → redistribution **unverified** | Zyla Labs location/sanctions clause **unverified**. Card/invoice. | Yes |
| **GoldAPI.io** | Free 150 req/mo; Pro $99/mo (unlimited REST, no WS); Business $169/mo (REST+WS+MCP) | 5 req/s per key, 10 req/s per IP | Free: 2-s update interval; paid "real-time" | XAU, XAG, XPT, XPD in 72 currencies; karat prices 24k–10k | OK (OpenAPI file) | Pricing page fetch failed; figures from goldapi.io docs/llms.txt via search + goldprice.dev review (2026-11-03) which says terms state data "is not an authoritative source for settlement or audit". Redistribution **unverified**. | **Unverified** | Yes |
| **TraderMade** (UK) | Daily £149/mo; Minute £199; Live £399; Streaming £599 (FX & crypto) | 50K–2.5M req/mo | Daily close / per-minute / live / ms WebSocket | 150+ currencies; **CFD symbols (indices, commodities) not included, priced on request**. Whether XAU/XAG count as FX here — **unverified**. | Good | Standard licence covers internal use + display to *your own signed-in customers*; public web pages and trading-platform display need quote. | UK entity; Iran eligibility **unverified**. | Yes (trial 1,000 req) |
| **Broker MT5 feed** (via `MetaTrader5` Python package) | Free with a broker account (demo works) | No published API quota; it is IPC to a local terminal | Real-time broker quotes | Whatever the broker lists (XAUUSD, XAGUSD; DXY only if broker offers a CFD) | Official MQL5 docs | Data belongs to the broker; use governed by broker's client agreement — redistribution normally not granted (**unverified per broker**). | Depends entirely on broker (see BROKER_OPTIONS.md). | Account login |

Sources (all fetched 2026-12-22 unless noted):
- Twelve Data pricing https://twelvedata.com/pricing ; terms https://twelvedata.com/terms
- Massive pricing (search excerpt of https://massive.com/pricing?product=currencies), KB https://massive.com/knowledge-base/article/which-plan-do-i-need-to-show-massive-data-in-my-app , market-data terms https://massive.com/legal/market-data-terms-of-service (excerpt), currencies KB https://massive.com/knowledge-base/article/what-asset-classes-are-availalbe-through-massives-currencies-subscription (excerpt), business https://massive.com/business-currencies (excerpt)
- OANDA intro https://developer.oanda.com/rest-live-v20/introduction/ ; dev guide https://developer.oanda.com/rest-live-v20/development-guide (excerpts)
- Finnhub https://finnhub.io/pricing
- Alpha Vantage https://www.alphavantage.co/premium/
- metals-api https://metals-api.com/pricing
- GoldAPI.io https://www.goldapi.io/api-documentation , https://www.goldapi.io/llms.txt (excerpts); review https://goldprice.dev/comparison/goldapi-io-review (excerpt)
- TraderMade https://tradermade.com/pricing
- MetaTrader5 Python https://www.mql5.com/en/docs/python_metatrader5 (excerpt)

### 1b. DXY specifically
DXY is an ICE index. None of the pages I opened confirmed a licensed real-time DXY feed on an entry plan. Common approaches (not verified per provider): (a) broker CFD on the dollar index via MT5, (b) compute a synthetic DXY from the six component FX rates using ICE's published weights — still subject to the FX provider's licence, and not the official index. **Unverified for every provider above.**

### 1c. Practical notes
- `MetaTrader5` Python package works through a locally installed MT5 terminal; third-party tutorials state it is Windows-only (Quantra glossary, excerpt). Fits a Windows desktop app; does not fit a Linux FastAPI server without a Windows host.
- Real-time vs delayed: metals-api and similar "metals price" APIs are snapshot services (10-min / 60-s updates), not tick feeds. Twelve Data WS, Massive Starter WS, OANDA streaming and MT5 are tick-level.

---

## 2. Iranian market (18k/24k gold, mazaneh/mesghal, Emami/half/quarter/gerami coins, free-market USD)

### 2a. Sources with a documented API

| Source | Price | Limits | Update frequency | Coverage | Docs | Licence / redistribution | Notes / risks |
|---|---|---|---|---|---|---|---|
| **Navasan** (navasan.tech) | Free: 120 req/month, key valid 3 months, not renewable. Standard: $30 / 6 mo, $55 / 12 mo. Golden: $45 / 6 mo, $80 / 12 mo. Paid in **USDT** (TRC20/BEP20), receipt by email. | Free 120/mo; Standard 42/h, 1,000/day, 30,000/mo; Golden 3,000/day, 90,000/mo | Free: every 2 hours; paid: "real-time" (لحظه‌ای) | `sekkeh` (Emami), `bahar`, `nim`, `rob`, `gerami`, `abshodeh` (mesghal of melted gold), `18ayar`, `usd_sell/usd_buy` (Tehran), Harat/Sulaymaniyah/Kurdistan/Mashhad dollar, bubbles (`bub_*`), `xau`/`usd_xau`, many currencies; OHLC history endpoint | Persian guide; base URL documented as **`http://api.navasan.tech`** (plain HTTP in docs) | Redistribution/commercial terms **not found** on the pages opened — unverified. Ask Navasan before showing data to other users. | Free tier too small for live polling (one `latest` call returns all items, but 120/mo ≈ 4/day). Key via Telegram bot @navasan_contact_bot. |
| **TGJU** (tgju.org) | Paid web service; prices **not public** — order via CRM (crm.tgju.org) | Not public | Not public (api.tgju.org shows "Last Market Value Sync … 1 second ago" — excerpt) | Full TGJU coverage (gold, coins, currencies, Sana, Nima, etc.) | Swagger link on english.tgju.org/api (apps.gateway.accessban.com) — not opened | **TGJU terms (fetched): all material and intellectual rights belong exclusively to TGJU; any copying or use of all or part of content, prices, data … is not permitted; violators pursued through judicial and police authorities; permitted only with a written agreement.** So scraping tgju.org pages is forbidden; the paid API is the authorised route. Free widgets/WordPress plugin are offered "lifetime free" for display (widget page excerpt). | Several GitHub projects (tgju-api-go, tgju-mcp) scrape TGJU's internal endpoints and state TGJU has "no documented public API" — these conflict with TGJU's terms. Not a legitimate option. |
| **BrsApi** (brsapi.ir) | — | — | — | — | — | **Gold & currency web services discontinued** (notice 1405/07/19). Existing subscribers: personal, non-public use only until expiry; no renewal; any public display banned. Other BrsApi services (TSETMC stock, commodity, crypto) continue. Free-key rules also ban building an API-reselling service. | Not usable for new GTS gold/FX work. |
| **AlanChand** | Basic 25 USDT / 3 mo, 70 USDT / yr (1,000 req/day); Pro 50 USDT / 3 mo, 150 USDT / yr (3,000/day) | as stated | every 5 min | currencies, gold, coins, crypto | — | **Excerpt only** (https://alanchand.com/en/media/api) — terms unverified | Token via Telegram bot. |
| **Talasanj** | Free key | 20,000 req/day | ~20 s; JSON/SSE/MCP | 18k gold, mazaneh, Emami, Tehran dollar, ounce | — | **Excerpt only** — terms unverified | Key via Telegram bot. |
| **Nerkhara** | Free, "also for commercial work", no key | — | rebuilt every 10 min | 78 rates incl. free-market Tehran USD, gold, coins | — | **Excerpt only** — claim of commercial use unverified | — |
| **ArzDigital console gold API** | Free plan with email verification | — | "every few minutes" | 18k, ounce, melted gold, Emami/Tamam/Nim/Rob/Gerami | — | **Excerpt only** | — |

Sources: Navasan https://www.navasan.tech/api (fetched) and https://www.navasan.tech/webserviceguide/ (excerpt); TGJU terms https://www.tgju.org/terms (fetched), https://english.tgju.org/api (excerpt), https://api.tgju.org/ (excerpt); BrsApi https://brsapi.ir/api-stop-gold-currency-1405 (fetched), https://brsapi.ir/tsetmc-exchange-free-bourse-api-key-request/ (excerpt); others as listed.

### 2b. Sites to treat as "no scraping"
- **tgju.org** — terms explicitly forbid copying/using prices and data without written agreement (above).
- Any site whose terms were not read should be treated as not permitting scraping until checked. I did not read terms for navasan.net (the consumer site), bonbast, alanchand.com, talasanj, nerkhara, arzdigital.

### 2c. Official / regulated sources
- Central Bank of Iran and the Iran Center for Exchange of Currency and Gold publish official/"exchange-centre" rates; **no documented public API found** this run.
- Iran Mercantile Exchange (IME) lists gold-coin futures/ETFs (per topfxbrokersreview, see BROKER_OPTIONS.md); market data access route **not researched**.

---

## 3. What I could not verify
1. Whether Twelve Data's Basic (free) plan returns XAU/USD as a forex pair or blocks it as a commodity; DXY availability anywhere at entry level.
2. GoldAPI.io, metals-api, Alpha Vantage, Finnhub, TraderMade: commercial/redistribution clauses and country restrictions (terms pages not opened or not found).
3. Whether any global provider will knowingly accept a subscriber resident in Iran; whether OFAC GL D-2 / 31 CFR 560.540 could cover market-data subscriptions (nothing found says it does).
4. Navasan's and AlanChand/Talasanj/Nerkhara's redistribution terms; TGJU API price list.
5. Whether Navasan's API supports HTTPS (docs show HTTP only).
