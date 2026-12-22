# Windows Code Signing Options — GTS installers

> **خلاصهٔ فارسی:** از ۲۰۲۴ گواهی EV دیگر هشدار SmartScreen را فوراً حذف نمی‌کند؛ هر گواهی (OV یا EV) باید به‌مرور «اعتبار» بسازد. Azure Artifact Signing (نام قبلی Trusted Signing) ماهی ۹٫۹۹ دلار است ولی برای «فرد» فقط در آمریکا و کانادا در دسترس است. CAهای بزرگ آمریکایی/بین‌المللی (DigiCert، Sectigo، SSL.com، IdenTrust) صراحتاً به اشخاص یا شرکت‌های مقیم ایران گواهی نمی‌دهند. SignPath Foundation برای پروژه‌های متن‌باز رایگان است، اما گواهی به نام خود SignPath صادر می‌شود و شرط مجوز OSI بدون دوگانه‌سازی تجاری دارد؛ وضعیت پذیرش پروژهٔ مالک ایرانی روشن نیست. Certum (لهستان) گواهی Open Source ارزان دارد؛ سیاست آن دربارهٔ ایران تأیید نشد. گزینهٔ بدون امضا هم ممکن است ولی هشدار قوی SmartScreen دارد. انتخاب با مالک است.

Fetched **2026-12-22**.

## 1. Key facts
- **SmartScreen & EV (changed 2024):** Microsoft: "Prior to 2024, EV certificates granted immediate SmartScreen reputation… SmartScreen reputation now accumulates over time… no certificate type (OV or EV) grants an immediate bypass." https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/distribution-feature-status (excerpt); confirmed by Microsoft's options page and DigiCert KB.
- Reputation builds per file hash and per **publisher certificate**; signing every release with the same identity lets publisher reputation carry forward. https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation (excerpt)
- Since **1 June 2023** CA-issued code-signing keys must live in certified hardware (USB token/HSM or cloud signing), so no plain .pfx for CI. https://zeroraised.com/blog/how-to-code-sign-a-windows-app-as-an-indie-developer (excerpt) — consistent with Sectigo FAQ ("FIPS-compliant hardware").
- EV is still required for Windows **driver** submissions (not relevant to GTS).

## 2. Options

| Option | Cost (as published) | Who can get it | SmartScreen | CI fit (GitHub Actions) | Iran-based individual |
|---|---|---|---|---|---|
| **Unsigned** (current v1.0.0) | $0 | anyone | Strong "unrecognized app / unknown publisher" warning; reputation restarts every version | trivial | Available |
| **Azure Artifact Signing** (formerly Trusted Signing) | Basic **$9.99/mo** (5,000 signatures), Premium $99.99/mo (100,000); $0.005 per extra signature | Public Trust: organisations in US, Canada, EU, UK, Australia, NZ, Japan, South Korea, Singapore, Switzerland, Norway, Israel; **individuals: US and Canada only**; identity must match government ID and Azure billing account | Builds over time (no instant bypass) | Good (official GitHub Action) | **Not available** as an individual (geography). Microsoft is a US company → OFAC also applies (inference). |
| **OV certificate from a CA** (DigiCert, Sectigo, SSL.com, Certum…) | Microsoft's guide: **$150–300/yr**; examples: SSL.com OV $129/yr; Certum Standard from €139 (code) / €169 (card set) / €209 (cloud); DigiCert ~$696/yr (secondary) | Organisation or individual (depends on CA) | Builds over time | Needs cloud HSM or token (many CAs sell cloud signing) | **DigiCert, Sectigo, SSL.com, IdenTrust explicitly do not issue to Iran** (see §3). Certum policy on Iran **unverified**. |
| **EV certificate** | Microsoft's guide: **$400+/yr**; Certum EV from €329 | Registered organisations only (Certum: companies only) | Same as OV since 2024 | as OV | Same restrictions as OV; also needs a registered company. |
| **SignPath Foundation (free for OSS)** | Free | OSS projects meeting conditions: OSI licence **without commercial dual-licensing**, no proprietary components, actively maintained, already released, MFA for all team members, defined author/reviewer/approver roles, "Code signing policy" on the project page, builds verifiably from source in CI, manual approval per release; foundation must be comfortable with the project's **verifiable reputation** | Builds over time; **publisher shown is "SignPath Foundation"**, not the owner | Designed for CI (GitHub) | No country rule stated on the conditions page. SignPath is an Austrian company (not verified this run); whether it accepts a project maintained from Iran is **unknown — ask them**. Would not fit if GTS is proprietary/BSL or dual-licensed. |
| **Certum Open Source Code Signing** | From €25 (code for own card) / €49 (SimplySign cloud) / €69 (card + reader); 1-year | **Individuals only**, open-source, **non-commercial** (revoked if used for commercially distributed software); identity verification required | Builds over time; shows "Open Source Developer <name>" | Cloud (SimplySign) variant exists | Certum is Polish (EU). EU Iran sanctions are targeted rather than a full embargo, but Certum's acceptance of Iranian residents is **unverified**; shop pages showed some variants "out of stock". |
| **Microsoft Store (MSIX)** | Free developer account (per Microsoft table) | Worldwide per Microsoft table | No SmartScreen warning (Store re-signs) | Requires MSIX packaging; Store account | Microsoft Store/Partner Center access from Iran **unverified** (US company → OFAC, inference). |

Sources:
- Microsoft options table: https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options (excerpt)
- Artifact Signing pricing & FAQ: https://azure.microsoft.com/en-us/products/artifact-signing (excerpt); SKU table https://learn.microsoft.com/en-us/azure/artifact-signing/how-to-change-sku (excerpt); eligibility https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart (excerpt)
- SignPath conditions: https://signpath.org/terms (fetched)
- Certum: https://www.certum.eu/en/code-signing-certificates/ , https://shop.certum.eu/open-source-code-signing-on-simplysign.html , https://support.certum.eu/en/code-signing-required-documents (excerpts)
- Price examples: https://dawloom.com/blog/code-signing-certificate-cost (excerpt, secondary)

## 3. Sanctions reality for an Iran-based individual (CAs)

| CA | Statement | Source |
|---|---|---|
| DigiCert | "Due to U.S.-imposed sanctions, DigiCert is legally prohibited or restricted from offering its products and services" to embargoed countries incl. **Iran (IR)** (KB modified 2026-12-08) | https://knowledge.digicert.com/solution/embargoed-countries-and-regions (excerpt) |
| Sectigo | "secure certificates of any type CAN NOT be issued to individuals or business entities in" … **IR – Iran** (also BY, CU, KP, RU, SY, parts of VE) | https://www.sectigo.com/knowledge-base/detail/Banned-Country-List-1527076085907 (excerpt) |
| SSL.com | Cannot issue to registrants in Cuba, **Iran**, North Korea, Syria | http://ssl.com/country-codes (excerpt) |
| IdenTrust | Prohibited from issuing to requests originating from embargoed countries incl. **Iran** | IdenTrust supported-countries PDF (excerpt) |
| Certum | **No statement found** either way | — |

Misrepresenting country of residence to a CA would breach the subscriber agreement and identity validation; this document does not suggest it.

## 4. What I could not verify
- Certum's and SignPath's position on applicants/maintainers resident in Iran.
- Microsoft Store developer registration availability from Iran.
- Current exact OV/EV prices at each CA on the day of purchase (prices change; most figures above are from the vendor or from Microsoft's ranges).
