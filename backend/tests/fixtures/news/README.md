# News / calendar test fixtures (provenance: FIXTURE)

| File | What it is |
|---|---|
| `bls_excerpt.ics` | Excerpt (Dec 2026 – Jan 2027 events) of the official BLS release calendar `https://www.bls.gov/schedule/news_release/bls.ics`, downloaded 2026-12-22. BLS material is public domain (cite BLS). Used only to test the .ics parser. |
| `bea_excerpt.ics` | Excerpt (Dec 2026 – Jan 2027 events) of the official BEA release calendar `https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics`, downloaded 2026-12-22 (folded lines kept). |
| `irna_fixture.xml` | Hand-written RSS 2.0 in the structure of IRNA's feed (`https://www.irna.ir/rss/tp/20`). Headlines are **invented test text**, not IRNA news. Includes a duplicate, a tracking-parameter URL variant, an undated item, an old item and a prompt-injection headline. |
| `fmp_fixture.json` | Hand-written JSON in the field layout FMP publishes for its economic calendar (shape unverified against the live API). Values are invented. |

None of these files is market data; tests label everything they ingest from here as FIXTURE.
