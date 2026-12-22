# MT5 Brokers (XAUUSD), Demo & API Access — and the Legal Reality for Iranian Residents

> **خلاصهٔ فارسی:** این سند هیچ بروکری را توصیه نمی‌کند و هیچ راهی برای دور زدن قانون یا تحریم پیشنهاد نمی‌دهد. واقعیت‌ها: (۱) بروکرهای بزرگ تحت نظارت (IC Markets، FP Markets، FxPro، FBS و طبق یک منبع ثانویه Exness و RoboForex) در اسناد خودشان ساکنان ایران را نمی‌پذیرند؛ (۲) در ایران قانونی که «معاملهٔ شخصی فارکس با بروکر خارجی» را صراحتاً جرم بداند پیدا نشد، ولی سازمان بورس در ۱۳۹۰ اعلام کرد هیچ بروکر خارجی مجوز فعالیت در ایران ندارد، معاملات ارزی بدون طرف دارای مجوز بانک مرکزی مشمول قانون قاچاق ارز است، و از مرداد ۱۴۰۲ «معاملات ارزی غیرمجاز و کارگزاری ارزی در فضای مجازی» در فهرست محتوای مجرمانه قرار گرفته؛ رأی قطعی دادگاه هم کارگزاری بدون مجوز فارکس را جرم دانسته است؛ (۳) واریز و برداشت از ایران با تحریم‌های آمریکا/اتحادیه اروپا و FATF برخورد می‌کند و VPN محل اقامت را عوض نمی‌کند. برای GTS حالت فعلی (فقط معاملهٔ کاغذی، معاملهٔ واقعی قفل) با این واقعیت سازگار است. حساب دمو MT5 (مثلاً سرور MetaQuotes-Demo) برای دریافت داده و تست ممکن است ولی شرایط استفادهٔ آن هم بررسی نشد.

Fetched **2026-12-22** unless marked. **Not legal advice.** Nothing here recommends a broker or a way around sanctions, KYC or Iranian law.

## 1. Technical: MT5 + Python API
- Official `MetaTrader5` Python package (`pip install MetaTrader5`) talks to a **locally installed MT5 terminal** via IPC: `initialize()` (optionally with path, login, password, server), `login()`, `copy_rates_*`, `copy_ticks_*`, `order_send`, `shutdown()`. https://www.mql5.com/en/docs/python_metatrader5 (excerpt)
- Third-party guides state the package is **Windows-only** (Quantra, excerpt) — consistent with a Windows desktop GTS; a Linux server would need a Windows host.
- Demo accounts: MT5 lets you open a demo by choosing a server and entering registration data (https://www.metatrader5.com/en/terminal/help/startworking/acc_open, excerpt). Tutorials use **MetaQuotes-Demo** (MetaQuotes' own server) — its data licence/terms **not checked**.
- OANDA alternative (non-MT5 REST): v20 REST works with v20/MT4-v20 accounts, demo (fxTrade Practice) at `api-fxpractice.oanda.com`, 120 req/s; **not available** at OANDA Global Markets and OANDA TMS per the intro page; OANDA Japan requires a live account + conditions for API on demo. https://developer.oanda.com/rest-live-v20/introduction/ ; https://help.oanda.jp/oanda/faq/show/226 (excerpts)

## 2. Broker table (what each broker's own documents say about Iran)

Compiled by topfxbrokersreview.com from brokers' own documents, checked 2026-11-29 (FxPro 2026-10-10); page fetched 2026-12-22. Regulation column from the same page.

| Broker | MT5 | XAUUSD | Demo | Regulation (entities) | Residents of Iran | Iranian citizens abroad |
|---|---|---|---|---|---|---|
| **IC Markets** | Yes (also MT4, cTrader, TradingView) | Yes (not re-verified) | Yes (not re-verified) | ASIC, CySEC; global Raw Trading Ltd — Seychelles FSA | **Not accepted** ("does not provide services for residents of … Iran") | Worded by residence |
| **FP Markets** | Yes | Yes (n.r.v.) | Yes (n.r.v.) | ASIC, CySEC, FSCA; global FP Markets Ltd, Saint Lucia (registration, not licence) | **Not accepted** (excludes citizens and residents; FATF/EU/UN lists) | Excluded by global entity |
| **FxPro** | Yes (also cTrader) | Yes (n.r.v.) | Yes (n.r.v.) | FCA, CySEC, SCB (Bahamas); Costa Rica entity | **Not accepted** ("does not offer CFDs to residents of … Iran") | Worded by residence; nationality asked |
| **FBS** | Yes | Yes (n.r.v.) | Yes (n.r.v.) | CySEC, ASIC; FBS Markets Inc. — Belize FSC | **Not accepted** ("citizens or residents", clause 1.14.13) | Excluded |
| **Axi** | Yes | Yes (n.r.v.) | Yes (n.r.v.) | FCA, ASIC, DFSA; AxiTrader LLC (SVG, registered not licensed) | **No published excluded-country list** — silence ≠ acceptance | Worded by residence |
| **Exness, RoboForex, Forex4you, AMarkets** | Yes (general knowledge) | — | — | not checked | **State they do not serve Iranian residents** (eazysignals.com, Oct 2026, **excerpt only**) | — |
| **OANDA** | MT4/MT5 at some divisions; v20 REST | XAU_USD | Practice account | Several divisions | **Unverified** | — |

Sources: https://www.topfxbrokersreview.com/countries/iran (fetched; cites FP Markets client agreement cl. 2.1, IC Markets Raw Trading Ltd terms, FxPro FAQ, FBS agreement & AML policy, Axi help centre); https://www.eazysignals.com/best-forex-brokers-in-iran (excerpt).

Some Persian/marketing sites list brokers that "accept Iranians" (e.g. eazysignals names LiteFinance, Global Prime). Their own statements and regulatory status were **not verified**; the same page warns acceptance at sign-up "does not confirm that using it is lawful under Iranian law".

## 3. Iranian law — what is established vs uncertain

| Point | Status | Source |
|---|---|---|
| SEO + Central Bank + prosecutors' working group (April 2011): forex firms soliciting investment in Iran are illegal and unlicensed; no foreign broker operates legally in Iran | Official statement | Hamshahri Online report, 2011-04-05: https://www.hamshahrionline.ir/news/131517 (excerpt) |
| Unlicensed brokerage / acting as forex broker for others in Iran is criminal (Securities Market Law art. 49); final court ruling 1395/10/29 | Established (judicial ruling) | National judicial rulings system: https://ara.jri.ac.ir/Judge/Text/33393 (excerpt) |
| "Any unauthorized currency transactions in cyberspace (buy/sell, remittance, futures/'fardaei'), currency brokerage and advertising them, without Central Bank permission" listed as criminal content (clause H-12), Aug 2023 | Official (CBI) | https://cbi.ir/showitem/27993.aspx (excerpt) |
| Currency transactions where no party is a CBI-licensed bank/exchange count as smuggling (Anti-Smuggling of Goods and Currency Law, art. 2 mokarrar, amended Jan 2022) — relevant to funding a foreign account | Reported by secondary source citing the law | topfxbrokersreview (fetched) |
| A statute expressly criminalising an *individual* trading on their own account with a foreign broker | **Not found** — several Iranian legal/finance sites say no such statute exists; the area is described as a "grey zone" | iranbroker.net, daftarvakil.ir, chortkee.com (excerpts) |
| Tax: Iranian residents taxable on worldwide income (Direct Taxes Act art. 1); 2025 speculation/profiteering tax law covers gold/FX/crypto gains | Secondary source | topfxbrokersreview (fetched) |
| Legal domestic alternatives: SEO-licensed brokers on TSE, Fara Bourse, **IME (gold-coin futures/options, commodity ETFs)**, Energy Exchange | Secondary source | topfxbrokersreview (fetched) |

## 4. International sanctions/AML layer (why brokers refuse)
- **FATF** call for countermeasures on Iran (restated 2026-10-30, per secondary source).
- **US ITSR** (31 CFR 560): US persons may not supply services to persons in Iran; non-US financial institutions dealing with Iran may be sanctioned.
- **EU Regulation 2025/1975** (2025-09-29): bans transfers between EU financial institutions and Iranian banks/exchange offices except authorised purposes.
- **UN snapback** measures from 2025-09-27 (disputed by China/Russia).
- US designated Iranian crypto exchanges incl. **Nobitex** (2026-06-02).
All per topfxbrokersreview (fetched), which links the primary texts (eur-lex, ecfr.gov, home.treasury.gov). Primary texts **not opened** this run.

KYC: brokers assign the entity by **country of residence**, verify ID/address, and account opening includes a declaration that details are true; a VPN does not change residence, and a mismatch can lead to account closure and withheld funds (same source).

## 5. Relevance to GTS (facts only)
- Current GTS design (paper trading only, live trading locked in code) avoids placing real orders.
- Using an MT5 **demo** account purely as a data source is technically possible; whether a given broker/MetaQuotes demo terms permit that use, and whether opening one from Iran conflicts with the broker's restricted-country terms, is **unverified** — demo sign-ups at the brokers above may be subject to the same country rules.
- Any future "live" mode would sit inside the legal uncertainty described in §3–4; this document takes no position.

## 6. What I could not verify
- Each broker's current XAUUSD contract specs, demo availability, and whether demo registration is also closed to Iran.
- OANDA's position on Iranian residents.
- MetaQuotes-Demo terms of use.
- Primary texts of the Iranian anti-smuggling amendment, FATF statement, EU Reg. 2025/1975 (relied on a secondary summary that links them).
