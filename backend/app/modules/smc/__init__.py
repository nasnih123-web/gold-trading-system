"""Smart Money Concepts (SMC) detectors - HEURISTIC technical-analysis labels, never market truth or a profit signal.

Every detector is an independent pure module working on CLOSED candles only (see `common.closed_only`). Each event
carries `index` (the bar it is anchored to) and `confirmed_index` / `confirmed_at` (the first closed bar at which the
event could be known). Re-running a detector on any prefix of the data yields exactly the events with
`confirmed_index` inside that prefix, with identical core fields (no look-ahead, no repainting). Only the nested
`state` (filled / mitigated / invalidated as of the last bar) evolves forward as new bars arrive.

Definitions: docs/algorithms/SMC.md.
"""

DISCLAIMER = (
    "Heuristic, rule-based chart annotations computed from closed candles. They are analytical labels, not market "
    "truth, not a forecast and not a trading signal; no profit is implied."
)
ALGORITHM_VERSION = "smc/1.0.0"
