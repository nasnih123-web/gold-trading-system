# Increment 3 — News and Economic Calendar

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §5 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** the News page is no longer an empty placeholder. Out of the box it shows the **FOMC meeting dates**
(transcribed from the Federal Reserve's page, labelled MANUAL, dates only, 2027 tentative) and nothing else. The official
BLS / BEA release schedules and IRNA headlines are implemented and **disabled until the owner enables them** (no key
needed; the owner has not chosen a news provider). A paid calendar (FMP) is key-gated and `NOT_CONFIGURED`. Official
schedules provide **dates/times only — no consensus forecast**; forecasts need a paid vendor (OWNER DECISION). No source was
called live in tests: parsers ran on saved official .ics excerpts and hand-written FIXTURE feeds.

## 1. Commits

| Commit | Content |
|---|---|
| `de56c3f` | Backend: news/calendar model (migration `0008`), normalization, categories, impact, dedupe, freshness, revisions, look-ahead-safe markers, alerts, prompt-injection containment, sources, API, tests |
| `3437da8` | Frontend: News page (calendar day/week, filters, headlines, sources, alerts), chart event markers, component tests |
| `de96413` | Test fix: fixtures read as UTF-8 (Windows CI decoded the Persian fixture with cp1252) |

## 2. What was built

| Area | Files |
|---|---|
| Normalized shapes, categories, impact, dedupe keys, freshness | `backend/app/modules/news/core.py` |
| Parsers (RSS 2.0 / Atom, iCalendar) and sources | `backend/app/modules/news/sources.py` |
| Untrusted-data envelope, injection signals | `backend/app/modules/news/prompt_safety.py` |
| Ingest service (poll, upsert, revisions, near-duplicates, alerts, per-source health/back-off, loop) | `backend/app/services/news_feed.py`; loop started in `backend/app/main.py` (`GTS_NEWS_POLL_INTERVAL_SECONDS`, default 900 s, off in tests) |
| API | `backend/app/api/routes/news.py`: `/news/sources`, `/news/sources/config`, `/news/refresh`, `/news/calendar`, `/news/items`, `/news/markers`, `/news/alerts`, `/news/ai-brief` |
| DB | `backend/alembic/versions/0008_news.py` — `news_items`, `economic_events` (new tables only) |
| Secret | `calendar_api_key` (OS keychain) |
| UI | `frontend/src/features/News.tsx` (rewritten), `ChartPage.tsx` (event markers), `services/api.ts` types |
| Tests | `backend/tests/test_inc03_news.py` (14; 2 re-run on PostgreSQL), fixtures `backend/tests/fixtures/news/` (README states provenance), `frontend/tests/news.test.tsx` (4) |

## 3. Sources and terms (read 2026-12-22)

| Source | Default | Terms / attribution | Gives |
|---|---|---|---|
| Federal Reserve FOMC calendar (transcribed) | **enabled, no network** | US Government page; attribution shown. Fed: “Each meeting date is tentative until confirmed at the meeting immediately preceding it.” | 2026 + 2027 decision days, SEP flag; **no release time on that page → DATE_ONLY** |
| BLS release schedule `.ics` | disabled | “everything that we publish … is in the public domain … we do ask that you cite the Bureau of Labor Statistics” (bls.gov/opub/copyright-information.htm) | CPI, Employment Situation (NFP/unemployment), PPI, JOLTS, ECI, import/export prices — exact ET times → UTC |
| BEA release schedule `.ics` | disabled | Citation appreciated; must not suggest endorsement (bea.gov/help/guidelines-for-citing-bea) — attribution says “BEA does not endorse this application” | GDP, Personal Income and Outlays (PCE), trade — UTC times |
| IRNA economy RSS | disabled | Feed copyright: “نقل مطالب با ذکر منبع بلامانع است” | Headline + short summary + link only (no full text), trust label STATE_MEDIA |
| Financial Modeling Prep economic calendar | NOT_CONFIGURED | Paid plan; display needs FMP's separate agreement; JSON field names follow FMP's published examples — **shape unverified live** | actual / forecast / previous / impact |
| FRED | not implemented | Requires a non-endorsement notice, pass-through of terms, and a “not located in a restricted country” representation (research) — **OWNER DECISION** | — |
| TGJU, Forex Factory, any site without an API | not supported | TGJU forbids reuse; no scraping anywhere | — |

## 4. Design (documented, testable)

* **Normalization** — `NewsItem` (source, title, summary ≤ 500 chars, URL, language, `published_at`, attribution, trust,
  provenance, categories) and `CalendarEvent` (source, external id, title, `scheduled_at` UTC, `time_precision`
  EXACT/DATE_ONLY, tentative, country, currency, impact + `impact_source`, actual / forecast / previous / unit, provenance,
  source URL, attribution). Naive timestamps are refused; floating iCal times without TZID are refused (never guessed);
  BLS's non-IANA `US-Eastern` is mapped to `America/New_York`.
* **Categories** — keyword rules (English + normalized Persian) for FOMC, FED, CPI, PCE, NFP, UNEMPLOYMENT, GDP, RATES,
  INFLATION, USD, PPI, IRAN_FX, IRAN_GOLD, IRAN_ECONOMY; “ارزش” (value) is not taken as “ارز” (currency).
* **Impact** — GTS heuristic (HIGH: FOMC / rate decisions, CPI, NFP, PCE, GDP; MEDIUM: PPI, JOLTS, retail sales,
  unemployment-only; LOW: rest), marked `impact_source=GTS_HEURISTIC`; a provider's own rating is kept as `PROVIDER`.
* **Duplicates** — exact: canonical URL (https, host without www, tracking parameters and fragment removed) or source +
  normalized title + day; near-duplicate: same normalized title (NFKC, Arabic→Persian letters, no ZWNJ/diacritics/
  punctuation) within ±48 h from any source → stored with `duplicate_of`, hidden by default.
* **Old news never new** — freshness from **publication** time only: NEW (≤ 6 h, configurable), RECENT (≤ 2 days), OLD,
  UNDATED (no time), FUTURE_DATED (> 5 min ahead). Ingest time is shown separately and never changes freshness. Lists
  sort by publication time (undated last).
* **Revisions** — every change of actual / forecast / previous / scheduled time is appended to `revisions` with its time;
  a previous figure changed at/after release goes to `revised_previous` (original kept). `actual_published_at` = first time
  GTS saw the actual.
* **Look-ahead safety** — `/news/markers?as_of=` hides an actual (and revisions / revised previous) first seen after
  `as_of`; scheduled times stay (schedules are public in advance).
* **Alerts** — HIGH events within `alert_minutes` (default 60) create one Notification (category NEWS, warning) each;
  `/news/alerts` feeds the page banner.
* **Failure isolation** — each source has its own persisted health (`market_provider_states`, id `news:<source>`) with the
  same back-off / rate-limit / auth rules as market data; one failing source never stops the others.
* **Parser hardening** — DOCTYPE/ENTITY refused before XML parsing (XXE / entity expansion), 3 MB cap, HTML stripped.
* **AI and untrusted text** — `/news/ai-brief` builds one user message: rules first, then the items as JSON inside an
  `untrusted_data` envelope, then the owner's question marked trusted. Envelope tags, chat-template tokens and control /
  zero-width characters are removed from item text; instruction-like text is flagged (`injection_signals`) and shown with a
  warning in the UI. The AI gateway has no tools — it returns text only and cannot place, approve or size orders or change
  risk (unchanged from v1).

## 5. Status per mission item (§5)

| Item | Status | Evidence |
|---|---|---|
| News provider interface + economic calendar provider interface | **FIXED** | `Source` (`news()` / `events()`), `test_api_defaults_no_network_fomc_built_in` |
| Normalization, publication / event time, country, currency, impact, actual / forecast / previous / revision, category | **FIXED** | `test_bls_ics_parses_eastern_time_to_utc_and_categories`, `test_bea_ics_unfolds_lines_and_reads_utc`, `test_fmp_adapter_is_key_gated_and_maps_fields`, `test_api_calendar_filters_revisions_markers_lookahead_and_alerts` |
| Gold-relevant categories (FOMC, Fed, CPI, PCE, NFP, unemployment, GDP, rates, inflation, USD) | **FIXED** | `test_classification_impact_and_normalization` |
| Duplicate detection | **FIXED** | `test_api_ingest_dedupe_freshness_attribution_and_failure_isolation` (tracking-link copy = duplicate; next-day same title = near duplicate) |
| Source attribution + trust | **FIXED** | same test; `frontend/tests/news.test.tsx` |
| Old news never shown as new | **FIXED** | `test_freshness_old_news_is_never_new`, API test (just-ingested 3-week-old item = OLD; undated = UNDATED) |
| Official schedule adapters (FOMC, BLS, BEA) | **PARTIAL** — parsers verified on real official files saved 2026-12-22; FOMC built in; BLS/BEA live fetch **NOT TESTED** (disabled by default; enabling is the owner's call) | `evidence/inc03/inc03_pytest_news.txt` |
| RSS adapter (IRNA, attribution) | **PARTIAL** — FIXTURE-tested; live feed NOT TESTED; disabled by default | `test_rss_parser_strips_html_keeps_attribution_and_refuses_xxe` |
| Paid calendar adapter, key-gated, NOT_CONFIGURED | **PASS** (NOT_CONFIGURED without key; FIXTURE-tested with a key; live shape unverified) | `test_fmp_adapter_is_key_gated_and_maps_fields` |
| Consensus forecasts | **OWNER DECISION** — official sources do not publish them; needs a paid vendor | — |
| Iranian economy / FX / gold news | **PARTIAL** — IRNA economy RSS; no Iranian calendar source with a documented API was found (research §4) | — |
| External text untrusted in AI prompts + prompt-injection test | **FIXED** | `test_prompt_injection_is_wrapped_flagged_and_cannot_escape_the_envelope`, `test_api_ai_brief_wraps_untrusted_news` |
| UI daily / weekly calendar; impact / currency / country filters | **FIXED** | `News.tsx`; `frontend/tests/news.test.tsx`; API filter assertions |
| News markers on chart | **FIXED** (HIGH events mapped to the first bar at/after the event, toggle in Indicators) | `newsMarkers` test; `/news/markers` test |
| Publication & ingest time, source and trust shown | **FIXED** | `news.test.tsx` |
| High-impact alerts | **FIXED** (notification once per event + page banner) | API test (`alerts` 1 then 0) |
| fa / en, RTL / LTR | **PASS** — all new strings bilingual, external text rendered `dir="auto"`, Jalali dates via `fmtDate` in Persian | `news.test.tsx` (fa label) |
| Migration `0008` SQLite + PostgreSQL | **PASS** | `test_migration_0008_on_sqlite_upgrade_downgrade`, `evidence/inc03/inc03_alembic_pg.txt`, CI backend |
| AI news brief with a real model | **NOT TESTED** — no AI key; gateway mocked | — |

## 6. Test results (after Increments 2 + 3)

| Suite | Result | Evidence file |
|---|---|---|
| ruff | PASS | `evidence/inc03/inc03_ruff.txt` |
| mypy (94 files) | PASS | `evidence/inc03/inc03_mypy.txt` |
| Increment 2 tests | 21 passed | `evidence/inc02/inc02_pytest_market_data.txt` |
| Increment 3 tests | 14 passed | `evidence/inc03/inc03_pytest_news.txt` |
| pytest SQLite (full, local) | **288 passed, 32 skipped, 0 failed** (skips = PostgreSQL-only re-runs) | `evidence/inc03/inc03_pytest_sqlite_full.txt` |
| Alembic PostgreSQL 17 (local): downgrade base → upgrade → check → downgrade 0006 → upgrade | PASS | `evidence/inc03/inc03_alembic_pg.txt` |
| pytest PostgreSQL 17 (local) | **32 passed, 0 failed** | `evidence/inc03/inc03_pytest_pg.txt` |
| frontend typecheck / lint | PASS | `evidence/inc03/inc03_fe_typecheck.txt`, `inc03_fe_lint.txt` |
| vitest | **61 passed** (7 files) | `evidence/inc03/inc03_fe_vitest.txt` |
| vite build | PASS | `evidence/inc03/inc03_fe_build.txt` |
| CI (GitHub Actions, `workflow_dispatch`) | see `evidence/inc03/CI_RUNS.md` | `evidence/inc03/CI_RUNS.md` |

Baseline (Increment 1) → now: backend 253 → 288 passed (+35), PostgreSQL 27 → 32 (+5), frontend 54 → 61 (+7). No test
removed or weakened (one count updated for the four new instruments). SHA-256 of every evidence file:
`evidence/inc02/SHA256SUMS.txt`, `evidence/inc03/SHA256SUMS.txt`.

## 7. Owner decisions / open items

* **OWNER DECISION** — enable BLS / BEA schedules and IRNA headlines (free; attribution handled) or choose a paid calendar
  with forecasts (FMP, Trading Economics …; display/redistribution licences differ — research §2).
* **OWNER DECISION** — FRED (actual values) given its terms (restricted-country representation).
* **OPEN** — FOMC release time-of-day (page gives dates only); Iranian economic calendar source; AI brief UI button (API
  exists); per-symbol relevance beyond currency (e.g. IRR events for Iranian instruments once an Iranian source exists).
