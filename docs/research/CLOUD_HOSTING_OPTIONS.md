# Cloud Hosting Options — FastAPI + PostgreSQL (multi-user GTS)

> **خلاصهٔ فارسی:** ارائه‌دهندگان آمریکایی (DigitalOcean، Render، Fly.io، Railway) در شرایط استفاده، کاربر مقیم کشور تحریم‌شده یا استفادهٔ مغایر با قوانین صادرات آمریکا را ممنوع کرده‌اند؛ DigitalOcean صراحتاً ایران را نام می‌برد. Hetzner (آلمان) در شرایطش ایران را جزو کشورهای محدود (طبق رژیم تحریم آمریکا) آورده و کاربران ایرانی گزارش رد حساب داده‌اند. پرداخت هم با کارت بین‌المللی است. ارائه‌دهندگان ایرانی (آروان‌کلاد، لیارا، پارس‌پک و …) پرداخت تومانی و PostgreSQL مدیریت‌شده دارند و از داخل ایران حتی هنگام قطع اینترنت بین‌الملل در دسترس می‌مانند، ولی در آن شرایط سرور داخلی به APIهای خارجی (مثل منابع قیمت جهانی) دسترسی ندارد. هزینه‌ها و جزئیات در جدول آمده؛ انتخاب با مالک است.

Fetched **2026-12-22** unless "excerpt only". Prices exclude VAT unless stated. Toman figures are list prices at fetch time and change often.

## 1. Comparison

| Provider (HQ) | Cost band for small app + DB | Managed Postgres | Backups | TLS | Reachability from Iran | Sanctions / payment |
|---|---|---|---|---|---|---|
| **Hetzner Cloud** (Germany) | VPS from ~€5.49–6.49/mo (CX/CPX entry; CX plans often "not available"); 20 TB EU traffic | **None** (self-run Postgres on VPS) | Snapshots/backups (paid add-on; not re-checked) | Self-managed (e.g. Let's Encrypt) | hetzner.com loads from Iran (buildiran.now test, 2026-12-16, excerpt) | Terms: no export/re-export to sanctioned countries; secondary tracker lists **Iran** among restricted countries "by regime – US sanctions (OFAC)". Account vetting may ask passport/ID; users report Iranian registrations rejected (forum/blog excerpts). Card/PayPal. |
| **DigitalOcean** (US) | App Platform ~$10 + Managed PG from **$15.15/mo** (1 GiB/1 vCPU, 10–30 GiB) | Yes (PG Standard/Advanced) | Included with managed DB (details not re-checked) | Managed on App Platform | Not tested | ToS §5.7: user represents they are **not located in a country subject to OFAC sanctions, "currently Cuba, Iran, North Korea, Syria, and the Crimea region"**. |
| **Render** (US) | Web from $7/mo; Postgres from $6/mo (256 MB) / $19 (1 GB) / $40 (2 GB); free tiers with limits | Yes; PITR 3 days (Hobby) / 7 days (Pro); HA, replicas | PITR + logical exports on paid | **Automatic TLS** | Not tested | Terms: user warrants they are not "a citizen or resident of or located in" a region targeted by OFAC sanctions. |
| **Fly.io** (US) | Machine from ~$2.19/mo; Managed PG Developer **$4/mo**, Basic $38, Starter $72 (+$0.28/GB) | Yes; HA + automated backups on all plans; PITR on Basic+ | Yes | Automatic (not re-checked) | Not tested | ToS: comply with US export laws; no export of US technical data in violation of US law. |
| **Railway** (US) | Hobby $5 min (incl. $5 usage), Pro $20 min; usage $10/GB RAM, $20/vCPU, $0.15/GB volume; small app + Postgres ≈ $10–35/mo (secondary estimates) | Postgres as a template service on a volume (billed as compute) | Not checked | Automatic for Railway domains (not re-checked) | Not tested | ToS: no use that violates "applicable export control laws". |
| **ArvanCloud** (Iran) | Cloud server from **997,740 Toman/mo** (1 vCPU/1 GB/25 GB); managed DB Basic from ~1.62M Toman/mo (1 CPU/1 GB/10 GB), Starter 2 CPU/2 GB/20 GB = €7.92/mo on EU price list | **Yes — MySQL & PostgreSQL**, HA up to 2 standby nodes (not on Starter), up to 3 read replicas | Managed DB backups: "Up to 7 days — Free" (EN pricing page) | CDN/edge TLS offered (not re-checked) | **Inside Iran**; also has Europe region | Toman payment (rial); EU price list in €. Starter plan "not suitable for production" per docs. |
| **Liara** (Iran) | PaaS from 750,000 Toman/mo (0.5 GB/0.5 vCPU); **DBaaS** same tiers (1 GB/1 vCPU = 1,300,000 Toman/mo); IaaS VPS from 1,475,000 Toman/mo + 300,000 Toman/mo IPv4; download traffic 2,500 Toman/GB | **Yes** (DBaaS) | Basic tier: no automatic backups; Silver: daily (7 days) + weekly etc., 90 GB backup space; Gold: hourly→monthly, 310 GB | Free SSL listed for object storage; PaaS custom domains (TLS not re-checked) | **Inside Iran** ("all plans located in Iran") | Toman, hourly billing from wallet |
| **ParsPack** (Iran) | **Not fetched this run** | Unknown | Unknown | Unknown | Inside Iran | Toman (assumed) — unverified |

Sources:
- Hetzner terms https://www.hetzner.com/legal/terms-and-conditions (excerpt); restricted-country tracker https://lumvard.com/providers/hetzner/ (excerpt, secondary); prices https://trackvps.com/hetzner-cloud-pricing (excerpt); reachability https://buildiran.now/tools/hetzner (excerpt); vetting forum https://www.webhostingtalk.com/showthread.php?t=1816300 (excerpt)
- DigitalOcean pricing https://www.digitalocean.com/pricing/managed-databases (fetched); ToS https://www.digitalocean.com/legal/terms-of-service-agreement-november-2025 (excerpt)
- Render pricing https://render.com/pricing (fetched); terms http://render.com/terms (excerpt)
- Fly.io MPG https://fly.io/docs/mpg (excerpt), pricing https://fly.io/pricing (excerpt); ToS https://fly.io/legal/terms-of-service (excerpt)
- Railway pricing https://railway.com/pricing , https://docs.railway.com/pricing (excerpts); ToS https://railway.com/legal/terms (excerpt)
- ArvanCloud pricing https://www.arvancloud.ir/fa/pricing/cloud-server , https://www.arvancloud.ir/en/pricing/databases , DB plans https://docs.arvancloud.ir/fa/databases/datacenter-plans (excerpts)
- Liara pricing https://liara.ir/pricing/ (fetched)

## 2. Iran-specific operational factors
- **International internet shutdowns:** a server inside Iran stays reachable from inside Iran during a nationwide international cut, but cannot reach foreign destinations; a server abroad is unreachable from inside Iran during such a cut (Mehran Host article, 2026-09-16, excerpt). BrsApi also referenced a cut-off starting 1404/10/19. → An Iran-hosted GTS backend would lose global XAUUSD feeds during a cut; a foreign-hosted backend would lose its Iranian users.
- **Outbound restrictions from Iranian servers:** Mehran Host test reports QUIC/HTTP-3 dropped on the international path and Telegram API unreachable from an Iran server (excerpt) — relevant if data sources (e.g. Navasan key bot) or webhooks rely on these.
- **Data-residency/legal:** an Iran-hosted app is subject to Iranian law (computer crimes law, content rules); see BrsApi's shutdown of gold/FX price services for the legal sensitivity of publishing such prices.

## 3. What I could not verify
- ParsPack offerings and prices; Liara TLS details; ArvanCloud TLS/CDN pricing.
- Hetzner's current official stance (secondary tracker vs. Hetzner staff forum statement that it has customers from Iran but vets them).
- Actual sign-up/payment success from Iran for any foreign provider (not tested; would involve the user's own legal position).
