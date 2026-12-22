# Licence Options for the Public GTS Repository

> **خلاصهٔ فارسی:** مخزن عمومی بدون فایل LICENSE یعنی «همهٔ حقوق محفوظ»: دیگران فقط می‌توانند طبق قوانین گیت‌هاب کد را ببینند و fork کنند، ولی حق کپی، تغییر یا توزیع ندارند. گزینه‌ها: MIT و Apache-2.0 (آزاد و سهل‌گیر؛ هر کسی حتی رقیب تجاری می‌تواند استفاده کند؛ Apache حق ثبت اختراع صریح می‌دهد)، GPL-3.0 (هر کس نسخهٔ تغییریافته را توزیع کند باید سورس را با همان مجوز بدهد)، AGPL-3.0 (مثل GPL به‌علاوهٔ اینکه اگر نسخهٔ تغییریافته را به‌صورت سرویس شبکه‌ای اجرا کنند هم باید سورس بدهند)، BSL 1.1 (کد قابل دیدن است ولی استفادهٔ تولیدی محدود است و بعد از حداکثر ۴ سال به مجوز آزاد تبدیل می‌شود؛ متن‌باز نیست) و مالکیتی/همهٔ حقوق محفوظ. انتخاب مجوز روی امضای کد رایگان SignPath (فقط مجوز OSI بدون دوگانه‌سازی تجاری) و گواهی Open Source شرکت Certum (فقط نرم‌افزار غیرتجاری) هم اثر دارد. این سند توصیهٔ حقوقی نیست و انتخاب با مالک است.

Fetched **2026-12-22**. Not legal advice; Iranian copyright law (e.g. the Software Creators' Rights Protection Act) was **not analysed** here.

## 1. Default: public repo with no licence
GitHub Docs: "You're under no obligation to choose a license. However, without a license, the default copyright laws apply, meaning that you retain all rights to your source code and no one may reproduce, distribute, or create derivative works from your work." Under GitHub's Terms of Service other users can still **view and fork** a public repo. Making it private later does not remove existing forks/copies.
Source: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository

Current GTS state (per project memory): public repo, **no LICENSE file** → all-rights-reserved by default.

## 2. Comparison

| Licence | Type | Others may use commercially? | Must they publish their changes? | Network/SaaS clause | Patent grant | OSI open source? | Consequences for a commercial trading app owned by GTS's author |
|---|---|---|---|---|---|---|---|
| **MIT** | Permissive | Yes | No (keep notice only) | No | Not explicit | Yes | Anyone (incl. a competitor) can take the code into a closed product. Owner keeps full freedom to sell a closed version too. |
| **Apache-2.0** | Permissive | Yes | No (keep notices, state changes) | No | **Express patent grant** from contributors; trademark use not granted | Yes | Same as MIT plus patent clarity and explicit "no trademark" — name/logo stay protected. |
| **GPL-3.0** | Strong copyleft | Yes | Yes, **if they distribute** binaries/source (whole work under GPL) | No — running it as a hosted service is not "conveying" | Yes | Yes | Competitors can sell it but must ship source under GPL. A purely hosted (FastAPI) fork need not publish source. The owner, as sole copyright holder, may still dual-license (but see SignPath note). External contributions come under GPL unless a CLA is used. |
| **AGPL-3.0** | Strongest copyleft | Yes | Yes, on distribution **and** when a modified version is offered to users over a network (§13) | **Yes** | Yes | Yes | Closes the SaaS gap: anyone hosting a modified GTS server must offer its source to users. Many companies avoid AGPL code. |
| **BSL 1.1** (source-available) | Source-available, time-delayed open | Non-production use free; production use only via the licensor's "Additional Use Grant" or a paid licence | n/a | Defined by your Additional Use Grant | Not granted | **No** ("The Business Source License … is not an Open Source license") | Each version converts to the Change License (GPL-2.0-compatible or later) on the Change Date or after **4 years max**. Lets the owner block commercial competitors short-term while showing source. |
| **Proprietary / all rights reserved** (explicit notice) | Closed (source visible on GitHub) | No | n/a | n/a | n/a | No | Same as no licence but clearer; can add explicit terms (e.g. "view only, no use"). GitHub ToS still allows view + fork on a public repo. |

Sources: choosealicense.com licence summaries https://choosealicense.com/licenses/ ; AGPL-3.0 text (§13 Remote Network Interaction; §0 "Mere interaction with a user through a computer network … is not conveying" in the general definition) https://www.gnu.org/licenses/agpl-3.0.html ; BSL 1.1 text https://mariadb.com/bsl11/

## 3. Interactions with other owner decisions
- **Free code signing via SignPath Foundation** requires "an OSI-approved Open Source license **without commercial dual-licensing** for all components" and **no proprietary components**. → MIT/Apache/GPL/AGPL could qualify; BSL or proprietary would not; a GPL + paid-commercial dual licence would not. https://signpath.org/terms
- **Certum Open Source Code Signing** (≈€25–69) is issued to individuals and "If Certum determines that the certificate is being used to sign software distributed commercially, the certificate will be revoked." https://support.certum.eu/en/code-signing-required-documents (excerpt)
- **Third-party dependencies**: the chosen licence must be compatible with the licences of bundled libraries (Tauri, React, FastAPI etc. are mostly MIT/Apache — not re-verified this run). GPL/AGPL code cannot be bundled into a closed product.
- **Data licences are separate**: no code licence grants rights to market data from Twelve Data, Navasan, TGJU etc.; their terms still apply (see MARKET_DATA_PROVIDERS.md).
- **Trading-software liability**: all listed OSS licences disclaim warranty/liability; a commercial app would still need its own end-user terms and risk disclaimers (not researched).

## 4. Not verified
- Enforceability of foreign OSS licences and the default-copyright position under Iranian law.
- Licence inventory of GTS's current dependencies.
