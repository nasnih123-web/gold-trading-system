# Iranian Market Data (evaluation framework — no provider selected)

Instruments modelled: 18K gold (gram), melted gold (mesghal), Emami, Bahar Azadi, half and quarter coins, free-market USD, plus global ounce.

No free second-level source is assumed. Each candidate provider must be scored before integration:

| Criterion | Question |
|---|---|
| Legality / licence | Are we allowed to consume and store the data? |
| Latency | Seconds, minutes, or end-of-day? |
| Coverage | Which instruments, bid/ask or last only? |
| Access | Official API, feed, or only a web page (scraping = not acceptable without permission)? |
| Reliability | Uptime, history depth, revision policy |
| Access from outside Iran / sanctions | Can the API be reached from the deployment location? |

Adapters will be one class per provider implementing `MarketDataProvider`, stamping `provider_id`, `data_quality` (REALTIME/DELAYED/STALE) and `source_metadata`. Order placement for Iranian platforms depends on a platform with a legitimate API — open question for the owner.
