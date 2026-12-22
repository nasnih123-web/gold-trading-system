# Increment 2 — Market Data (provider architecture, global + Iranian markets, time series)

Branch `feature/roadmap-completion` · base of this increment `c123247` · Date 2026-12-22 · Mission spec §4 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** the architecture, adapters, storage and UI are implemented and tested, but **no real market-data
provider is connected**. The owner has not chosen one (research: `docs/research/MARKET_DATA_PROVIDERS.md`), so every
adapter reports `NOT_CONFIGURED` and GTS makes **no market-data network request** until a key is saved. All adapter
tests use hand-written HTTP responses labelled **FIXTURE**; nothing here is REAL-TESTED or production-proven.

## 1. Commits

| Commit | Content |
|---|---|
| `66030db` | `docs/research/*` — six owner-decision research files (market data, news/calendar, license, code signing, cloud, broker) |
| `ac276ca` | Provider registry, health, staleness, back-off, rate limits, failover, provenance + quality score; OANDA / Twelve Data / Navasan adapters; provider ticks + persisted health (migration `0007`); instruments XAGUSD, DXY, IR-GOLD24, IR-GERAMI |
| `a972d70` | Iranian unit model; tick → OHLC (M1…W1); chunked/streaming CSV import (#29); market API; tests (incl. PostgreSQL re-runs) |
| `8f3e28a` | Markets / Chart UI: provider status card, provenance / age / quality per quote, Iranian units converter; component tests |

## 2. What was built

| Area | Files |
|---|---|
| Provenance labels + quality score | `backend/app/modules/market_data/provenance.py` |
| Provider interface, health, registry, failover, back-off, rate limit, staleness | `backend/app/modules/market_data/providers.py` |
| Adapters (key-gated) | `backend/app/modules/market_data/adapters.py` — `OandaProvider` (v20 pricing, bid/ask), `TwelveDataProvider` (`/quote`, last price only), `NavasanProvider` (`/latest`, Iranian gold/coins/free USD) |
| Iranian market model | `backend/app/modules/market_data/iran.py` |
| Time series | `backend/app/modules/market_data/timeseries.py` (bar alignment, aggregation, gaps, `StreamingCsv`, `IncrementalValidator`) |
| Feed service (poll, store, health persistence, background loop) | `backend/app/services/market_feed.py`, `backend/app/main.py`, `backend/app/core/config.py` (`GTS_MARKET_POLL_INTERVAL_SECONDS`, default 60 s, off in tests) |
| Quote precedence | `backend/app/services/quotes.py` |
| API | `backend/app/api/routes/market.py` (`/market/providers`, `/market/providers/config`, `/market/providers/refresh`, `/market/ticks/{symbol}`, `/market/series/{symbol}`, `/market/iran/units`, `/market/iran/convert`), `backend/app/api/routes/datasets.py` (`/datasets/uploads…`) |
| Secrets | `backend/app/core/secrets.py` — new names `twelvedata_api_key`, `oanda_api_token`, `navasan_api_key` (OS keychain, never in DB/logs) |
| DB | `backend/alembic/versions/0007_market_data.py` — `provider_ticks`, `market_provider_states`, `dataset_uploads`, `dataset_upload_chunks` (new tables only) |
| UI | `frontend/src/features/MarketProviders.tsx` (new), `Markets.tsx`, `ChartPage.tsx`, `common.tsx` (Provenance / Staleness / Quality badges), `TradingDesk.tsx` + `Dashboard.tsx` (null-safe bid/ask) |
| Tests | `backend/tests/test_inc02_market_data.py` (21), 3 of them re-run on PostgreSQL in `test_postgres.py`; `frontend/tests/market-data.test.tsx` (3) |

## 3. Design (documented, testable)

* **Provenance** — exactly one of `REAL, PROVIDER_VERIFIED, USER_VERIFIED, USER_DECLARED, MANUAL, DEMO, FIXTURE, UNDECLARED`
  on every quote (`provenance` + legacy `data_quality`). A provider quote is `REAL`; owner input `MANUAL`; synthetic `DEMO`.
* **Quality score (0–100)** — base by provenance (REAL 100 … DEMO/FIXTURE capped at 10, UNDECLARED 20), minus: stale −40,
  no source timestamp −50, older than half the limit −10, no bid/ask −10, invalid spread −30, delayed −15, snapshot −5,
  unknown delivery −5, provider currently failing −20. Reasons are returned with the score and shown as a tooltip.
* **Staleness** — `FRESH | STALE | NO_TIMESTAMP | FUTURE` from the **source** timestamp against `max_age_seconds`
  (default 300 s, configurable). Same rule as the risk engine, which refuses stale quotes for fills (Increment 1).
* **Quote precedence** — fresh provider quote → owner MANUAL quote → stale provider quote (shown STALE) → DEMO.
  `fallback_reason` says why a lower source was used.
* **Registry** — per-symbol priority (default registration order OANDA → Twelve Data → Navasan; owner can override),
  failover asks the next provider only for the symbols still missing. Back-off 5 s × 2ⁿ⁻¹ capped at 15 min (deterministic);
  HTTP 429 honours `Retry-After` (else ≥ 60 s); 401/403 → `ERROR`, retried hourly (no hammering a bad key); any adapter
  exception (bad JSON, bug) is caught and recorded — the app and the other providers keep working. Invalid quotes
  (ask < bid, non-positive, future timestamp) are rejected and the next provider is asked.
* **Health** (`market_provider_states`, JSON) — status, last attempt / success / error, consecutive failures, next retry,
  rate-limited-until, latency, counters; survives restarts. **Last update** = newest stored tick of that provider.
* **Ticks** (`provider_ticks`) — bid / ask / last / volume, `source_timestamp` + `received_timestamp` (UTC), provenance,
  delivery (REALTIME / DELAYED / SNAPSHOT / UNKNOWN), quality, unit, meta. Unique `(user, provider, symbol, source_ts)`
  makes re-polling idempotent (a NULL source time is not de-duplicated — documented).
* **Last-price-only sources** (Twelve Data `/quote`): bid/ask stay `null` — no spread is invented; the risk engine treats
  such a quote as INVALID, so it is displayed but never filled.
* **Iranian units** (`iran.py`) — physical units with explicit weight × fineness and cited sources: troy ounce 31.1034768 g;
  24k gram (nominal 1.000); 18k gram 0.750; mesghal 4.608 g × 0.705 (mazaneh basis; 4.6083 g accepted as override);
  Emami / Bahar 8.13598 g, half 4.0665 g, quarter 2.03325 g, gerami 1.01 g, all 0.900 (fa/en Wikipedia “Bahar Azadi
  Coin”). Conversion = same price per gram of pure gold: 18k gram = mazaneh / 4.33152 (4.3318 with 4.6083 g).
  Intrinsic value from XAUUSD × USD/IRR and the “bubble” are analytics only. `LOT` is refused everywhere in this module;
  broker lots convert only through the contract spec.
* **Navasan units** — Navasan publishes **Toman** (inferred from the magnitudes in its documentation); GTS stores **IRR**
  and multiplies by 10, explicitly (`price_unit` option `TOMAN|RIAL`, recorded in every tick's meta).
* **Time series** — bars aligned in UTC (M1…H4 epoch grid, D1 00:00 UTC, W1 Monday 00:00 UTC); ticks after `now` are
  ignored; the last bar is `complete=false` while open; gaps reported (weekend vs other). Local / Jalali display only in
  the UI (`fmtDate` with `fa-IR`).
* **Chunked import (#29)** — `POST /datasets/uploads` → `PUT …/chunks/{seq}` (in order, ≤ 8 MB each, optional SHA-256 per
  chunk, total ≤ 512 MB) → `POST …/complete`. Chunks are parsed as a stream (lines may straddle chunks), candles inserted in
  batches of 5,000, hash + validation computed incrementally, up to 2,000,000 rows; out-of-order or duplicate timestamps
  are errors (never silently re-sorted). The result hashes exactly like a one-shot import of the same file (verified),
  so de-duplication works across both paths. Failed uploads store nothing.

## 4. Status per mission item (§4)

| Item | Status | Evidence |
|---|---|---|
| 4.1 Provider interface + registry | **FIXED** | `test_priority_override_and_health_round_trip`, `test_not_configured_providers_make_no_network_call` |
| 4.1 Health, connection status, last update | **FIXED** | `test_api_series_from_ticks_and_health_survives_restart`, `test_api_poll_stores_ticks_quotes_become_real_then_stale_then_manual` |
| 4.1 Source + receive timestamps, staleness | **FIXED** | `test_staleness_states`, `test_api_poll_…` (REAL → STALE after 10 min; risk engine refuses) |
| 4.1 Retry / back-off / reconnection | **FIXED** (polling adapters: reconnection = next successful poll after back-off) | `test_failover_backoff_and_recovery`, `test_backoff_is_exponential_and_capped` |
| 4.1 Rate-limit handling | **FIXED** | `test_rate_limit_honours_retry_after_and_auth_error_is_not_hammered` |
| 4.1 Failover | **FIXED** | `test_failover_backoff_and_recovery`, `test_one_broken_adapter_never_crashes_and_invalid_quotes_fail_over` |
| 4.1 Provenance labels + data-quality score | **FIXED** | `test_provenance_labels_and_quality_score_rules`, `test_api_default_is_demo_not_configured_and_no_network`, `frontend/tests/market-data.test.tsx` |
| 4.1 One provider failing never crashes the app | **FIXED** | `test_one_broken_adapter_never_crashes_…` (KeyError + non-JSON contained); background loop catches per user |
| 4.2 XAUUSD / XAGUSD adapters (bid, ask, last, spread, volume, timestamp, provider, quality, REALTIME/DELAYED) | **PARTIAL** — implemented for OANDA v20 (bid/ask, REALTIME) and Twelve Data (last only); **tested with FIXTURE HTTP only**; real connection NOT TESTED (no key) | `test_adapters_parse_documented_shapes` |
| 4.2 DXY | **OWNER DECISION** — instrument exists; no adapter maps it by default because no entry-level licensed DXY feed was confirmed (research §1b). Owner can map a provider symbol via `symbol_map` | `test_api_poll_…` (DXY stays DEMO, never filled from another symbol) |
| 4.3 Iranian model (18k/24k gram, mazaneh/mesghal, Emami/Bahar/nim/rob/gerami, free USD), explicit conversions, not LOTs | **FIXED** | `test_iranian_units_conversions_are_explicit`, `test_api_iran_units_and_convert` |
| 4.3 Navasan adapter (key-gated) | **PARTIAL** — FIXTURE-tested; Toman→IRR assumption and HTTP-only endpoint need confirmation on first real call (OWNER DECISION to subscribe) | `test_adapters_parse_documented_shapes` |
| 4.3 24k gram from a provider | **OPEN** — Navasan has no 24k code; IR-GOLD24 stays DEMO/MANUAL; a derived value is offered only in the converter (not as a quote) | — |
| 4.4 Provider research / comparison, no scraping, NOT_CONFIGURED until chosen | **PASS** — `docs/research/MARKET_DATA_PROVIDERS.md`; TGJU (terms forbid reuse) not supported; nothing scraped | `test_not_configured_providers_make_no_network_call` |
| 4.4 Provider choice | **OWNER DECISION** | — |
| 4.5 Ticks (if supported), OHLC M1…W1 | **FIXED** (ticks from polled quotes; OHLC aggregated from ticks; dataset candles as before) | `test_bar_alignment_and_incomplete_last_bar_and_no_future_ticks`, `test_api_series_…` |
| 4.5 Dataset hash / reproducibility, UTC-aware storage | **PASS** (existing) / **FIXED** for streaming import | `test_streaming_parser_matches_one_shot_parser_and_validator`, `test_chunked_upload_api_equals_single_import_and_dedupes` |
| 4.5 Gap reporting | **FIXED** (series gaps + incremental validator identical to `validate`) | same tests |
| 4.5 Chunked / streaming large CSV import (KNOWN_ISSUES #29) | **FIXED** | `test_chunked_upload_api_equals_single_import_and_dedupes` (SQLite + PostgreSQL) |
| Chunked upload UI | **OPEN** — API only; the Data page still uses the one-shot import (≤ 30 MB) | — |
| Markets / Chart pages show provider status, provenance, staleness honestly | **FIXED** | `frontend/tests/market-data.test.tsx`; CI Playwright screenshots |
| Migration `0007` on SQLite + PostgreSQL | **PASS** | `test_migration_0007_on_sqlite_upgrade_downgrade`; `evidence/inc03/inc03_alembic_pg.txt`; CI backend job |
| Streaming quotes (WebSocket) | **OPEN** — polling only (default 60 s); OANDA streaming / Twelve Data WS not implemented | — |
| Real-provider verification | **NOT TESTED** — requires the owner's key | — |
| Live trading lock | **PASS** — unchanged; no adapter can send orders (read-only interfaces) | existing `test_live_*` |

## 5. Tests

| Suite | Result | Evidence |
|---|---|---|
| Increment 2 tests (SQLite) | **21 passed** | `evidence/inc02/inc02_pytest_market_data.txt` |
| Full backend after Increment 2 (local) | 274 passed, 30 skipped (skips = PostgreSQL re-runs) | CI run below |
| PostgreSQL 17 after Increment 2 (local) | 30 passed | CI run below |
| vitest after Increment 2 | 57 passed (6 files) | CI run below |
| CI `workflow_dispatch` @ `8f3e28a` | **success** — backend, frontend, windows ([50998009054](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50998009054)) | `evidence/inc03/CI_RUNS.md` |

Final numbers including Increment 3 are in `INCREMENT_03_NEWS.md` §6. Baseline → after Increment 2: backend 253 → 274
(+21), PostgreSQL 27 → 30, frontend 54 → 57. No existing test was weakened; `test_quotes_are_tagged_demo` now expects 12
instruments instead of 8 (four instruments added).

## 6. Behaviour changes the owner should know

1. Markets lists 12 instruments (new: XAGUSD, DXY, IR-GOLD24, IR-GERAMI); IR-MELTED is labelled “Melted gold / Mazaneh (mesghal, 705)”.
2. Quotes now carry provenance, age and a quality score. A quote can have `bid/ask = null` (last-price-only source) and is then never used for a fill.
3. With a 300 s default limit, Navasan's free plan (2-hour updates) shows STALE — correct, but the owner may want a per-provider limit (OWNER DECISION below).
4. Background market polling starts with the app but does nothing until a provider key is saved.

## 7. Owner decisions / open items

* **OWNER DECISION** — choose a global provider (OANDA account, Twelve Data plan, other) and an Iranian provider (Navasan or other); licences for personal vs multi-user display differ (research §0).
* **OWNER DECISION** — DXY source (broker CFD, licensed feed, or none); per-provider staleness limits for snapshot feeds.
* **OWNER DECISION / verify** — Navasan price unit (Toman assumed) and HTTPS availability (docs show http://; key would travel unencrypted).
* **OPEN** — WebSocket streaming; chunked-upload UI; 24k gram provider quote; cross-provider price cross-check that would allow `PROVIDER_VERIFIED`.
