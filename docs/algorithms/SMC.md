# SMC detectors — algorithm definitions

Module: `backend/app/modules/smc/` · version `smc/1.0.0` · API `GET /api/v1/chart/smc` · tests
`backend/tests/test_inc04_smc.py`, `backend/tests/test_inc04_chart_api.py`.

> **Heuristic analysis, not market truth.** These are rule-based labels computed from historical candles. They are not
> forecasts, not trading signals and imply no profit. Different but equally valid definitions exist in the SMC community;
> the ones below are the ones this software implements, exactly.

## Common rules

* **Input:** OHLC candles in strictly ascending UTC time order (unsorted input is rejected). Prices are floats for
  analysis only (orders and P&L elsewhere use Decimal).
* **Closed candles only.** A bar opened at `t` with timeframe `tf` is closed when `t + tf <= as_of`. With no `as_of`
  (a stored historical dataset) every stored bar counts as closed. The forming bar is excluded unless the caller asks for
  **provisional mode** (`provisional=true`), in which case events confirmed on the unclosed bar carry `provisional: true`
  (sessions in progress likewise).
* **Every event** has `index` / `time` (the bar it is anchored to), `confirmed_index` / `confirmed_at` (the first closed
  bar at which it could be known), its defining fields (prices, direction, label) and a nested `state` that is the only
  part allowed to change as later bars arrive.
* **No look-ahead / no repainting (tested):** running a detector on bars `[0, k)` returns exactly the events of the full
  run whose `confirmed_index < k`, with identical defining fields. `state` only moves forward
  (FVG: UNFILLED → MITIGATED → FILLED; OB: ACTIVE → MITIGATED → INVALIDATED).
* **Timeframe change:** a higher timeframe is built by `common.resample` on the UTC grid (H4 buckets at 00/04/08… UTC,
  D1 at 00:00 UTC, W1 Monday 00:00 UTC). Only **complete** buckets are emitted (a bucket is complete when its last source
  bar closes at or after the bucket end), so a partial H4 bar is never presented as closed. Detectors then run on the
  resampled series as on any other.
* Parameters (API query): `swing_length` n (default 2), `fvg_min_size` (price units, default 0),
  `equal_tolerance` (fraction, default 0.0003), `last` (bars analysed, default 1500), `as_of`, `provisional`.

## Swing high / low (`swings.py`)

Bar `i` is a **swing high** when `high[i] > high[j]` for all `j ∈ [i−n, i−1]` and `high[i] >= high[j]` for all
`j ∈ [i+1, i+n]`. **Swing low** mirrors with lows (`<` before, `<=` after). Ties resolve to the earliest bar.
`confirmed_index = i + n`. Bars without `n` neighbours on both sides are never swings.

## Market structure (`structure.py`)

**Labels.** Each swing high vs the previous swing high: higher → `HH`, lower → `LH`, equal → `EQH`. Swing lows: higher →
`HL`, lower → `LL`, equal → `EQL`. The first swing of each kind is unlabelled.

**Breaks.** Walking closed bars in order, keep the most recent confirmed, not-yet-broken swing high and swing low; a
swing is usable from `confirmed_index + 1` (the confirming bar cannot also break it). A **bullish break** is the first
bar whose **close** is strictly above that swing high; **bearish** — close strictly below the swing low. A wick through
the level is not a break (see sweeps). Trend starts `UNKNOWN`:

* break against the current trend (bullish while BEARISH, bearish while BULLISH) → **CHoCH**, trend flips;
* otherwise (same direction, or UNKNOWN) → **BOS**, trend set to the break direction.

Each swing level breaks at most once. Event: anchored at the broken swing, `confirmed_index` = breaking bar,
`level`, `trend_before`.

## Fair Value Gap (`fvg.py`)

For consecutive closed bars `a = i−1`, `b = i`, `c = i+1`:

* **Bullish FVG:** `low[c] > high[a]` → gap `[bottom = high[a], top = low[c]]`.
* **Bearish FVG:** `high[c] < low[a]` → gap `[bottom = high[c], top = low[a]]`.
* Gaps with size `<= fvg_min_size` are ignored (touching candles are not a gap).
* Anchored at `b`, `confirmed_index = i + 1`.

State (bars after `c`): bullish — **MITIGATED** from the first bar with `low <= top`, **FILLED** from the first bar with
`low <= bottom`; bearish mirrors with highs. `fill_pct` = deepest penetration / gap size. Otherwise **UNFILLED**.

## Order Block (`order_blocks.py`)

For every BOS/CHoCH confirmed at bar `k` that broke the swing anchored at bar `s`:

* **Bullish OB** (bullish break): the **last bearish candle** (`close < open`) in bars `[s, k−1]`.
* **Bearish OB** (bearish break): the **last bullish candle** (`close > open`) in `[s, k−1]`.
* Zone = that candle's full range `[low, high]`. No qualifying candle → no OB. `confirmed_index = k`.

State after `k`: bullish — **INVALIDATED** on the first close strictly below the zone low; **MITIGATED** on the first
bar with `low <= zone high` (before invalidation); else **ACTIVE**. Bearish mirrors (close above the high invalidates,
`high >= zone low` mitigates).

## Equal highs / lows (`liquidity.py`)

Two **consecutive** confirmed swing highs with `|p2 − p1| <= equal_tolerance × p1` → `equal_highs`, `level = max`.
Swing lows likewise → `equal_lows`, `level = min`. Anchored at the later swing, confirmed with it.

## Liquidity sweep (`liquidity.py`)

Keep every confirmed swing level not yet swept or broken (usable from the bar after confirmation; at most the 50 most
recent per side). On closed bar `k`:

* **Bearish sweep** (buy-side liquidity taken): `high[k] > swing-high level` and `close[k] <= level`.
* A close strictly above the level is a **break** (structure), not a sweep. Either way the level is consumed.
* **Bullish sweep** mirrors with swing lows. `confirmed_index = k`.

## Premium / discount (`zones.py`)

Dealing range as of a bar: the most recent confirmed swing high and swing low. `equilibrium = (high + low) / 2`. Last
close above equilibrium → **PREMIUM**, below → **DISCOUNT**, equal → **EQUILIBRIUM**; `position_pct` = where the close
sits in the range. Undefined until one swing of each kind is confirmed or when `high <= low`. Each range change is an
event confirmed with the swing that changed it.

## Session high / low (`zones.py`)

Fixed **UTC** windows (no daylight-saving adjustment — a documented simplification): ASIA 00:00–09:00, LONDON
07:00–16:00, NEW_YORK 12:00–21:00. A bar belongs to a session when it opens at/after the window start and closes at/before
its end. Only for timeframes ≤ H1 and UTC-stored timestamps (stored datasets are UTC); otherwise `available: false` with a
reason. A session is reported once the window has ended (confirmed by the bar that closes exactly at the end or the first
closed bar opening after it); the running session only in provisional mode.

## Known limits

* Real-market validation is **NOT TESTED**: the repository has no real dataset with provenance; integration tests use the
  labelled synthetic FIXTURE `docs/evidence/fixtures/fixture-xauusd-h1.csv`.
* Session windows ignore DST; London/New York local opens shift by one hour part of the year.
* Swing length, tolerance and FVG minimum size are judgement parameters; defaults are not optimised for any market.
