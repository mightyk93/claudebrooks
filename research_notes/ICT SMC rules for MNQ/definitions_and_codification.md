# ICT / SMC: objective, codeable definitions for a 5m-entry / 15m+1h-map MNQ model

**Labels used throughout.** `[ICT]` means attributed to Michael J. Huddleston (ICT). In this session that attribution comes only through secondary sources (see the caveat below). `[COMMUNITY]` means a practitioner, blogger or indicator-vendor interpretation. `[CODE]` means read directly from open-source code in this session. `[PROPOSAL]` is the researcher's own rule for making a concept objective. It is not sourced and needs a backtest. All times are America/New_York (ET).

**Source-access caveat (important for the report writer).** The session network blocked fetches from `www.tradingview.com` and `www.luxalgo.com`, so no page from those sites was read in full. To read them, `www.tradingview.com` and `www.luxalgo.com` have to be allowed in the session's network settings. LuxAlgo's indicator logic was read instead from a GitHub mirror of its CC BY-NC-SA Pine v5 source. ICT's own videos and transcripts were not reached. Every `[ICT]` attribution below therefore comes through secondary sites and search-result summaries. GitHub raw files were fully readable, so `[CODE]` findings are first-hand.

---

## 1. Exact definitions: FVG, displacement, order block, swings, BOS / CHoCH / MSS, premium/discount and OTE

### Takeaway
The three-candle FVG, "last opposite candle before an impulse" for the order block, fractal swings, and the 50% equilibrium / 62–79% OTE are stable enough to code. Practitioners differ, and must be parameterised, on: FVG minimum size, FVG mitigation (first touch vs. CE vs. full fill), OB zone (body vs. full range; "last opposite candle" vs. "lowest candle in the leg"), swing length N, close vs. wick breaks, and the MSS-vs-CHoCH distinction.

### Cited Findings

**Fair value gap (FVG)**
- `[COMMUNITY]` An FVG is a three-candle imbalance in which the wicks of candle 1 and candle 3 do not overlap. — [TradeZella "Key ICT Concepts"](https://www.tradezella.com/learning-items/key-ict-concepts), [theinnercircletraders.com OB guide](https://www.theinnercircletraders.com/ict-order-block/) (search summary)
- `[CODE]` `smartmoneyconcepts.fvg()`:
  - A bullish FVG is flagged on the **middle** candle *i* when `high[i-1] < low[i+1]` and candle *i* closes above its open. A bearish FVG needs `low[i-1] > high[i+1]` and a down-close candle *i*.
  - For a bullish gap, Top = `low[i+1]` and Bottom = `high[i-1]`.
  - There is **no minimum-size filter**.
  - `join_consecutive=True` merges back-to-back same-direction FVGs into one, using the highest top and the lowest bottom.
  - **Mitigation is the first touch.** A bullish FVG counts as mitigated at the first bar from *i+2* onward with `low <= Top`.
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py); [README](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/README.md)
- `[CODE]` LuxAlgo "Smart Money Concepts" FVG (Pine v5):
  - A bullish FVG needs `low > high[2]` **and** `close[1] > high[2]` (the middle candle closes beyond candle 1's high) **and** `delta_per > threshold`. Here `delta_per = (close[1]-open[1])/open[1]*100`, the middle candle's % body.
  - **Auto threshold** (default on): `ta.cum(abs(delta_per))/bar_index*2`, i.e. 2× the running average absolute % body of the middle candle.
  - The box is split at the gap midpoint.
  - The FVG is deleted only when `low < bottom` for a bullish gap, i.e. a **full fill**.
  - Optional higher-timeframe source via `request.security(..., fvg_tf, ...)`.
  - Source: [LuxAlgo SMC Pine mirror (glenr4/TradingScripts)](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[ICT]` via `[COMMUNITY]`: "Consequent encroachment" (CE) is the midpoint (50%) of an FVG. A pullback through CE "has consumed half the gap and is one step from failing." — search summary citing [chartinglens OTE article](https://chartinglens.com/blog/ict-optimal-trade-entry-ote) and [fxnx ICT Fibonacci/OTE](https://fxnx.com/en/blog/ict-fibonacci-ote-golden-entry-deconstructed)
- `[COMMUNITY]` **Inversion FVG (IFVG):** when price breaks through an FVG, the same zone can flip roles (support becomes resistance or vice versa). — search summary of [TradeZella](https://www.tradezella.com/learning-items/key-ict-concepts) / [ictkillzone.com](https://www.ictkillzone.com/ict-breaker-vs-mitigation). No source found that defines "break through" as a body close vs. a wick, so the exact trigger is a gap (see Inferences).

**Displacement**
- `[COMMUNITY]` One script implementing the "ICT 2022 model" requires a displacement filter. It says a structure break alone "is not enough": the breaking move must pass the displacement filter, and it looks for an FVG inside the impulse between the raid and the break. — search summary of [TradingView "ICT 2022 Model" script](https://www.tradingview.com/script/YejmvDrr/) (page not fetchable here)
- `[COMMUNITY]` Some authors separate CHoCH from MSS by displacement: CHoCH is a plain structure break needing no displacement, while MSS adds displacement. — search summary of [backtrex MSS vs CHoCH](https://backtrex.com/en/blog/market-structure-shift-vs-choch), [ictflow](https://ictflow.com/blog/ict-mss-vs-choch-explained)
- No source found gives a numeric displacement threshold (e.g. body ≥ k×ATR). Every numeric version below is a `[PROPOSAL]`.

**Order block (OB), breaker, mitigation**
- `[ICT]` via `[COMMUNITY]` definitions:
  - A bullish OB is the **last down-close candle before an upward impulse**; a bearish OB is the last up-close candle before a downward impulse. Several sources also require the impulse to break structure and/or leave an FVG.
  - The zone is drawn as the open-to-close **body** in one guide and the **full candle** range in another.
  - Source: search summary of [theinnercircletraders.com](https://www.theinnercircletraders.com/ict-order-block/), [priceactionlover](https://priceactionlover.com/learn/order-block), [tradingstrategyguides](https://tradingstrategyguides.com/what-is-an-order-block-in-ict-trading-core-definition-chart-guide/)
- `[COMMUNITY]` Mitigation and invalidation:
  - A bullish OB is mitigated/invalidated when price **closes below its low**.
  - Another guide invalidates an OB when a **candle body closes beyond the opposite extreme**.
  - "Mean threshold" (ICT term) is referenced to the OB body, but no fuller computation was found.
  - Source: same search summary as above
- `[COMMUNITY]` A **breaker block** is a failed OB that changes role. It requires a **body close** through the OB (a wick is not enough) and is then expected to act from the opposite side. — search summary of [plisio breaker guide](https://plisio.net/education/breaker-block-trading), [ictkillzone breaker vs mitigation](https://www.ictkillzone.com/ict-breaker-vs-mitigation)
- `[CODE]` `smartmoneyconcepts.ob()`:
  - Trigger: a bar **closes** above the most recent swing high (each swing used once).
  - The bullish OB is **not** "last down-close candle". It is the candle with the **lowest low** between that swing high and the break bar (last occurrence on ties), defaulting to the previous candle. The zone is that candle's full high–low range.
  - Mitigation: wick (`low < bottom`), or body (`min(open,close) < bottom`) when `close_mitigation=True`. The OB is then flagged `breaker`.
  - The breaker is removed when `high > top`.
  - Volume fields: OBVolume = vol[t]+vol[t-1]+vol[t-2]; "Percentage" = min/max of (vol[t]+vol[t-1], vol[t-2]).
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)
- `[CODE]` LuxAlgo OB:
  - Built on a close-crossover structure break.
  - The OB is the bar with the **minimum low** (bullish) or **maximum high** (bearish) inside the broken-swing → break interval. Bars whose range ≥ **2× ATR(200)** are skipped (or ≥ 2× cumulative mean range when the filter is "Cumulative Mean Range"). Default filter is `'Atr'`.
  - The zone is that bar's full high–low.
  - The OB is removed when **close** < bottom (bullish) or close > top (bearish).
  - The last 5 OBs are shown.
  - Source: [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)

**Swing highs/lows (fractals)**
- `[CODE]` smc.py `swing_highs_lows(swing_length=50)`:
  - A bar is a swing high if `high == high.shift(-L).rolling(2L).max()`. In effect the window is the L−1 bars before and the L bars after.
  - A cleanup loop forces alternation: of two consecutive same-type swings, it keeps the more extreme.
  - It also **force-labels the first and last bars** as swings.
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)
- `[CODE]` LuxAlgo `swings(len)`:
  - Looks only to the **right**. A top is set at bar t−len when `high[len] > ta.highest(len)`, i.e. it exceeds the following len bars, and the state was not already "top".
  - Defaults: `length = 50` for swing structure (min 10) and `5` for internal structure.
  - Source: [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[COMMUNITY]` Equal-highs detection in LuxAlgo uses `ta.pivothigh(3,3)` ("Bars Confirmation" = 3), i.e. a classic N=3 fractal. — same Pine source

**BOS / CHoCH / MSS**
- `[CODE]` smc.py `bos_choch(close_break=True)` uses the last 4 alternating swings:
  - **Bullish BOS:** L1 < L2 < H1 < H2 (higher low, then a higher high), stamped at H1.
  - **Bullish CHoCH:** H2 > H1 > L1 > L2 (a lower low followed by a high that breaks H1).
  - Level = H1. The break bar is the first **close** (or high if `close_break=False`) beyond the level from index+2.
  - Unbroken signals are deleted, as are earlier signals whose break came at or after a later one's break.
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)
- `[CODE]` LuxAlgo:
  - The break is `ta.crossover(close, swing_high)`, a **close** break.
  - It is labelled CHoCH if the prior trend state was bearish (`trend < 0`), else BOS. Trend then flips to +1.
  - Internal structure additionally needs the internal swing ≠ the swing-structure level, plus an optional "confluence" candle filter.
  - That filter (`bull_concordant := high - math.max(close, open) > math.min(close, open - low)`) appears to have an operator-placement bug (`math.min(close, open - low)`); researcher observation.
  - Source: [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[COMMUNITY]` MSS vs CHoCH (sources conflict):
  - **(A)** CHoCH is the first break against trend; MSS is a break of the last significant opposing swing, or CHoCH + displacement.
  - **(B)** "ICT does not use CHoCH." ICT's MSS needs a **prior run on stops (liquidity sweep)** and a **break with displacement**; a break without a prior sweep is only a CHoCH.
  - One source notes there is no universal rule tying MSS to short-term and CHoCH to long-term.
  - Source: search summary of [backtrex](https://backtrex.com/en/blog/market-structure-shift-vs-choch), [ictflow](https://ictflow.com/blog/ict-mss-vs-choch-explained), [theinnercircletraders MSS](https://www.theinnercircletraders.com/ict-market-structure-shift/), [quartersequence](https://quartersequence.com/the-study/ict-market-structure/)
- `[ICT]` via `[COMMUNITY]` (2022 mentorship notes): "market structure shifts are only significant if price has first traded below sell-side liquidity or above buy-side liquidity." — search summary of [Scribd "ICT Notes"](https://www.scribd.com/document/686138475/ICT-Notes)

**Premium/discount, equilibrium, OTE**
- `[ICT]` via `[COMMUNITY]` OTE levels:
  - OTE is a retracement band of an impulse leg at 0.62–0.79, with **0.705** as the "sweet spot".
  - Classical Fibonacci tools use 0.618/0.786 for the same band; the difference is negligible.
  - Source: search summary of [chartinglens](https://chartinglens.com/blog/ict-optimal-trade-entry-ote), [fxnx](https://fxnx.com/en/blog/ict-fibonacci-ote-golden-entry-deconstructed), [audacity.capital](https://audacity.capital/trading-guides/optimal-trade-entry/)
- `[CODE]` LuxAlgo premium/discount:
  - The range runs from a trailing max (`trail_up`) to a trailing min (`trail_dn`) since the last swing-structure pivots.
  - **Premium** = top 5% (0.95–1.00), **Equilibrium** = 0.475–0.525, **Discount** = bottom 5%.
  - It is drawn only on `barstate.islast`, so it is a current-state visual, not a historical series.
  - Source: [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[CODE]` smc.py `retracements()` reports the current and deepest retracement % from the last swing high/low pair. — [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)

### Inferences
These `[PROPOSAL]` definitions are closed-bar. Let *t* be the bar that just closed on timeframe TF; all indicators use bars ≤ *t*.

- **ATR:** `ATR_TF = ATR(14)` on that TF. Use Wilder smoothing; ATR(200) as in LuxAlgo is too slow for intraday regime shifts.
- **FVG (bullish), detected at the close of candle 3 (= t):**
  - Conditions: `low[t] > high[t-2]`, `close[t-1] > open[t-1]`, and `close[t-1] > high[t-2]` (the LuxAlgo-style body check).
  - Zone: `[bottom = high[t-2], top = low[t]]`. `CE = (top + bottom)/2`.
  - Size filter variants:
    - (a) none (smc.py);
    - (b) `top − bottom ≥ max(2 ticks, 0.10×ATR_TF)`;
    - (c) LuxAlgo auto: the middle-candle % body > 2× its running mean.
  - Recommended default: (b). Grid-test 0.05–0.25×ATR.
  - Bearish is the mirror image.
  - Timestamp the event at **t**, not t−1. smc.py stamps t−1, which leaks one bar.
- **FVG state machine** (parameter `fvg_mitigation ∈ {touch, CE, full}`):
  - `touch`: the first bar after t with low ≤ top (smc.py).
  - `CE`: low ≤ CE.
  - `full`: low < bottom (LuxAlgo deletion rule).
  - **Invalidation:** a **close** < bottom → the bullish FVG dies and becomes a **bearish IFVG** with the same boundaries. The IFVG is active until a close > top, or until it has been traded into once (variant).
  - Max age: `fvg_max_bars` (e.g. 1h: 48 bars, 15m: 96, 5m: 78 = one RTH day). Untested defaults.
- **Displacement (bullish) at bar t:**
  - `body[t] = close−open ≥ k_disp × ATR_TF` (k_disp ∈ {1.0, 1.25, 1.5}).
  - `body/range ≥ 0.6`.
  - The close is in the top 25% of the bar's range.
  - Two-bar variant: the sum of two consecutive same-direction bodies ≥ 1.5×k_disp×ATR.
  - **Required:** the displacement leg (the bars from the sweep extreme to the MSS bar) contains ≥ 1 FVG per the definition above.
- **Swing (fractal) with confirmation lag:**
  - `swing_high` at bar p if `high[p] > max(high[p−N..p−1])` and `high[p] ≥ max(high[p+1..p+N])`.
  - Use strict on the left and ≥ on the right to resolve ties to the later bar, or choose a consistent rule.
  - It is **usable only from the close of bar p+N**. Store both `pivot_time` and `confirm_time`.
  - Defaults: 1h N=3, 15m N=3, 5m N=2. Lux internal = 5 and swing = 50 are the alternatives to test.
  - Optional alternation cleanup, applied causally: when a new confirmed high arrives and the last confirmed swing was also a high, replace it if the new one is higher. Never look ahead.
- **Structure state:** `trend ∈ {+1, −1}`.
  - **BOS up:** trend = +1 and a bar **closes** > the last confirmed, not-yet-broken swing high.
  - **CHoCH up:** trend = −1 and a close > the last confirmed swing high; trend flips to +1.
  - Parameter `break_source ∈ {close, wick}`. Default close, matching LuxAlgo and the smc.py default.
- **MSS (ICT-strict, variant B), bullish:** all four must hold:
  - (i) a sell-side liquidity sweep (see §2) occurred at bar s;
  - (ii) within `mss_window` bars after s (5m: ≤ 12 bars = 1h), a bar closes above the most recent confirmed swing high that formed **before** the sweep (the swing high that "caused" the down-leg);
  - (iii) the leg low(s)→MSS bar satisfies displacement;
  - (iv) it contains an FVG. The "first presented" FVG is the entry FVG.
  - With N=2 on 5m, the swing high must be confirmed by the time of the break. If it is not yet confirmed, use the highest high since the last confirmed swing low as a fallback variant.
- **Order block (bullish):**
  - Variant ICT: the last **down-close** candle (close < open) before the displacement leg that produced the BOS/MSS.
  - Variant smc.py/Lux: the lowest-low candle in the broken-swing→break interval; Lux also skips bars with range ≥ 2×ATR.
  - Zone variants: body `[open, close]` vs. full range `[low, high]`. Optional "mean threshold" = 50% of the zone.
  - Valid only if the OB leg created an FVG and broke structure.
  - Mitigated on first touch; invalidated on a **close** < zone bottom → becomes a bearish **breaker** zone.
- **Premium/discount:**
  - Dealing range on the mapping TF (1h, alt 15m) = the most recent confirmed swing high H and swing low L that bracket the current price. Rebuild when price closes outside the range.
  - `EQ = (H+L)/2`.
  - Discount = below EQ (longs only); premium = above EQ (shorts only).
  - LuxAlgo's 5% bands are a stricter "deep discount/premium" variant.
  - **OTE for entries** = 62%–79% retracement of the **MSS leg** (sweep extreme → MSS high), sweet spot 70.5%.

### Gaps
- ICT's own wording for FVG minimum size, the exact "mean threshold" computation and the IFVG trigger (wick vs. body) could not be verified from primary material. tradingview.com and luxalgo.com were blocked, and no transcript source was reached.
- No sourced numeric displacement threshold exists in the material found. All ATR multiples above are proposals.
- Whether ICT's MSS must break the *swing that preceded the sweep* or *any* short-term swing is described inconsistently across secondary sources.

---

## 2. Liquidity: equal highs/lows, BSL/SSL, session levels, sweeps, trapped traders, Judas swing

### Takeaway
Liquidity pools can be coded as (a) clusters of confirmed equal swing highs/lows within a volatility-scaled tolerance and (b) fixed reference levels: Asia/London session H/L, PDH/PDL, PWH/PWL and midnight open. A "sweep" is a trade beyond the level followed by a close back inside. Open-source tolerances differ: LuxAlgo uses 0.1×ATR(200); smc.py uses 1% of the *whole dataset's* range, which is look-ahead.

### Cited Findings
- `[CODE]` LuxAlgo EQH/EQL:
  - Uses consecutive `ta.pivothigh(eq_len, eq_len)` pivots, with `eq_len = 3` ("Bars Confirmation").
  - They are "equal" if `max − min < ATR(200) × eq_threshold`, with `eq_threshold = 0.1` (range 0–0.5; "Lower values will return fewer but more pertinent results").
  - Source: [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[CODE]` smc.py `liquidity(range_percent=0.01)`:
  - `pip_range = (max(high) − min(low)) × range_percent` over the **entire DataFrame**.
  - It groups swing highs within ±pip_range of an anchor swing until the "swept" bar (the first bar with `high ≥ level + pip_range`).
  - The output level is the average of the grouped swings, and a cluster needs ≥ 2 swings.
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)
- `[CODE]` smc.py `previous_high_low(time_frame='1D'|'1W'|...)`:
  - Resamples and returns the previous **completed** period's H/L, plus `BrokenHigh/BrokenLow` flags once price exceeds them.
  - It uses pandas resample bins, i.e. calendar boundaries in the index's timezone.
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)
- `[CODE]` In the LuxAlgo mirror inspected, PDH/PDL, PWH/PWL and PMH/PML come from `request.security(syminfo.tickerid, 'D', hl(), lookahead = barmerge.lookahead_on)` with `hl() => [high, low]` (no `[1]` offset). — [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[ICT]` via `[COMMUNITY]`:
  - The Judas swing is the manipulation leg: a move that temporarily breaks one side of a range to sweep liquidity, then may expand the other way. It is commonly placed in early London.
  - The **midnight open** (00:00 NY) is used with the Asian high/low to judge daily bias and liquidity targets.
  - In one bullish template, the Judas move dips below the midnight/session open.
  - Source: search summary of [LuxAlgo Judas Swing concept](https://www.luxalgo.com/library/concept/judas-swing/), [TMGM Judas swing](https://www.tmgm.com/en/academy/trading-academy/judas-swing), [fxnx PO3](https://fxnx.com/en/blog/mastering-the-ict-power-of-3-po3-strategy)
- `[COMMUNITY]` One TradingView script author cautions that "sweep-and-reverse" matches an enormous number of ordinary, low-quality wicks, so the pattern alone is weak evidence. — search summary of [TradingView PO3/AMD scripts](https://www.tradingview.com/script/U2dRoPqn-PO3-AMD-Matrix/)
- `[ICT]` via `[COMMUNITY]`: Silver Bullet sequence = price first takes liquidity, then leaves an FVG in the opposite direction; stop beyond the sweep, target the next liquidity pool. — search summary of [ictkillzone Silver Bullet](https://www.ictkillzone.com/ict-silver-bullet), [nqreplay](https://nqreplay.com/strategies/ict-silver-bullet-backtest/)

### Inferences
These are `[PROPOSAL]`s.

- **Reference levels.** Compute each causally, available only after its window closes:
  - **Asia range:** 20:00–00:00 ET. Variant: 18:00–00:00 (CME session open → midnight).
  - **London range:** 02:00–05:00 ET.
  - **NY pre-open:** 08:30 open price, 09:30 RTH open.
  - **Midnight open:** the open of the 00:00 ET 1m bar.
  - **PDH/PDL:** use the **CME trading day** 18:00 ET (D−1) → 17:00 ET (D), with an RTH-only variant (09:30–16:00).
  - **PWH/PWL:** Sunday 18:00 → Friday 17:00 ET.
  - Avoid the UTC calendar-day resample (smc.py default), which splits the CME session.
- **Equal highs (BSL cluster):**
  - Two or more confirmed swing highs (same TF, N per §1) whose prices lie within `tol = max(2 ticks, 0.10×ATR14_TF)`.
  - No higher swing high closes above the cluster between them.
  - The cluster level is the **max** of the members, since that is where buy stops sit (vs. smc.py's average).
  - The cluster becomes active only at the confirm time of its 2nd member.
  - Grid: tol 0.05–0.25×ATR, or fixed 4–12 ticks.
  - **MNQ tick = 0.25 index points.** This is the standard CME contract spec; it was not fetched in this session.
- **Sweep of BSL level X (bearish signal), on the entry TF (5m)** or 1m for precision:
  - Event: `high[t] ≥ X + sweep_min` (sweep_min = 1 tick, variant 0.05×ATR), and either:
    - (a) **same-bar rejection:** `close[t] < X`, or
    - (b) **delayed:** a close back below X within `K` bars (K=3 on 5m).
  - **Not a sweep** if price *accepts* above: two consecutive closes above `X + 0.25×ATR` before the reclaim.
  - The **sweep extreme** = the max high from the first breach to the reclaim bar. That price sets the stop.
- **Trapped traders (objective proxy):**
  - "Trapped breakout buyers" exist when at least one bar **closed** above X (a breakout entry signal for retail) and price then closed back below X within M bars (M=3).
  - Trap strength = the number of closes above X × volume on those bars (optional).
  - This is the "failed breakout" subset of sweeps.
- **Judas swing (daily):**
  - Between 00:00 and 10:00 ET (variant: within the London KZ 02:00–05:00), price trades below the midnight open **and** sweeps the Asia low (or PDL), then reclaims the midnight open by close. This gives a bullish Judas, with a bullish day-bias flag.
  - The bearish case is the mirror image.
- **Draw on liquidity (DOL):** the nearest **unswept** opposing pool, among 1h EQH/EQL, PDH/PDL, PWH/PWL, Asia/London H/L and 1h swing H/L, in the bias direction, at least `min_R × stop distance` away.

### Gaps
- No source found gives ICT's own numeric tolerance for "equal" highs/lows. LuxAlgo's 0.1×ATR(200) and smc.py's 1%-of-range are vendor choices.
- No source found settles ICT's official Asia-range window for index futures (19:00, 20:00 or 18:00 start).
- No quantitative definition of "trapped traders" from ICT was found; the proxy above is the researcher's own.

---

## 3. Time: killzones, Silver Bullet, macros, power of three

### Takeaway
Most sources agree on these windows (ET): London KZ 02:00–05:00 and Silver Bullet 03:00–04:00 / 10:00–11:00 / 14:00–15:00. The NY AM killzone varies by source: 07:00–10:00, 07:00–09:00, or 09:30–11:00 for RTH-focused index traders. The 09:50–10:10 macro is sourced. Other macro times were not verified. Power of three (AMD) maps Asia/London/NY to accumulation/manipulation/distribution.

### Cited Findings
- `[COMMUNITY]` London killzone **02:00–05:00 ET**. — search summary of [TradingView "Ultimate Guide to ICT Killzones"](https://my.tradingview.com/chart/US100/b1vcISfb-Ultimate-Guide-to-Master-ICT-Killzones), [TradingView ideas](https://www.tradingview.com/ideas/londession)
- `[COMMUNITY]` NY killzone **07:00–10:00 ET** in one source, **07:00–09:00 ET** in another. Asian KZ is commonly **20:00–22:00 ET**. — search summary of [LuxAlgo killzones concept](https://www.luxalgo.com/library/concept/killzones.md), [TradingView ideas/killzones](https://www.tradingview.com/ideas/killzones)
- `[ICT]` via `[COMMUNITY]` Silver Bullet windows **03:00–04:00, 10:00–11:00, 14:00–15:00 NY local time**. An innercircletrader.net page updated 3 May 2026 is quoted to that effect. — search summary of [TradingView macrotime](https://www.tradingview.com/scripts/macrotime), [eltraderfinanciado](https://www.eltraderfinanciado.com/en/blog/ict-killzones), [LuxAlgo killzones](https://www.luxalgo.com/library/concept/killzones.md)
- `[COMMUNITY]` Silver Bullet FVG timing variants:
  - (a) Only FVGs whose **third candle closes between 10:00 and 10:59** count.
  - (b) The **first presented FVG** of the MSS displacement must form during or immediately before the window.
  - Source: search summary of [nqreplay](https://nqreplay.com/strategies/ict-silver-bullet-backtest/), [algobars](https://algobars.com/strategy-templates/ict-advanced-models/ict-silver-bullet/), [wickcheck](https://wickcheck.com/backtests/ict-silver-bullet/)
- `[COMMUNITY]` **ICT macro 09:50–10:10 ET** is the second of three NY AM macros and a reference window for the AM session. — search summary of [TradingView ICT Kill Zones script](https://www.tradingview.com/script/znrCwqhe/), [TradingFinder Macros](https://cn.tradingview.com/scripts/msartmoney), [ROGUE ICT PRO](https://my.tradingview.com/scripts/ictkillzones)
- `[CODE]` smc.py default "kill zones" are hard-coded in **UTC**:
  - Asian KZ 00:00–04:00
  - London open KZ 06:00–09:00
  - New York KZ 11:00–14:00
  - London close KZ 14:00–16:00
  - Sessions: London 07:00–16:00, New York 13:00–22:00
  - Source: [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)
- `[ICT]` via `[COMMUNITY]` Power of Three (AMD) = Accumulation (range), Manipulation (false move / sweep, the Judas swing), Distribution (expansion). It is attributed to Michael J. Huddleston and applied per day, per week, or "every candle" on any TF. The usual mapping is Asia = A, London = M, NY = D. — search summary of [TradingView PO3 ideas](https://www.tradingview.com/ideas/powerofthree/), [mql5 PO3 guide](https://www.mql5.com/en/blogs/post/771729), [fxnx](https://fxnx.com/en/blog/mastering-the-ict-power-of-3-po3-strategy)
- `[COMMUNITY]` "ICT models have no audited public statistics, including for the Silver Bullet." — search summary of [eltraderfinanciado](https://www.eltraderfinanciado.com/en/blog/ict-killzones)

### Inferences
- smc.py's fixed-UTC windows drift by one hour across US DST changes; its "NY KZ 11:00–14:00 UTC" is 07:00–10:00 EDT but 06:00–09:00 EST. **Always define windows in America/New_York with tz-aware timestamps.**
- **[PROPOSAL] Window parameters for MNQ (ET):**
  - `KZ_LONDON = 02:00–05:00`
  - `KZ_NY_AM = 09:30–11:00` (the user's spec; variant 08:30–11:00 to include the 08:30 data release)
  - `SB_AM = 10:00–11:00`
  - `KZ_NY_PM = 13:30–16:00`, with `SB_PM = 14:00–15:00`
  - `MACRO_AM = 09:50–10:10`
  - No new entries after 15:45. Flat by 15:55, or by the existing project session rules.
- **[PROPOSAL] Entry gating:** the sweep may occur in or before the window (e.g. sweep at 09:35, MSS at 10:05), but the **entry FVG must complete (candle-3 close) inside the window**. Run variant (a) above as the strict test.
- **[PROPOSAL] PO3 as a daily filter:**
  - Long days: the NY session open (09:30) or midnight open is below the eventual target, and price has already traded below the midnight open (manipulation done).
  - Implement as a boolean feature, `manip_done_long = min(low since 00:00) < midnight_open`, and test as a filter, not a trigger.

### Gaps
- Other NY macro windows that are widely circulated were **not** verified in this session; recalled examples are 08:50–09:10, 10:50–11:10 and 13:10–13:40. They should be confirmed before use.
- No primary ICT source was reached to settle the NY AM killzone (07:00–10:00 vs. 08:30–11:00 vs. 09:30–11:00 RTH-only for indices).

---

## 4. Multi-timeframe workflow, entry, stop and targets

### Takeaway
The consensus "ICT 2022 / Silver Bullet" execution chain is: HTF draw on liquidity + POI → LTF liquidity raid → MSS with displacement → FVG → retrace into the FVG → entry. The stop goes beyond the sweep extreme (or beyond FVG candle 1) and the target is the opposing liquidity pool. Entry at the FVG edge vs. CE vs. a close-confirmation after the touch are all in circulation and should be backtest variants.

### Cited Findings
- `[COMMUNITY]` The "ICT 2022 Model" script's sequence is **liquidity raid → MSS → qualified displacement → FVG → retracement → entry**. After price touches the FVG, it waits for a **close beyond the opposite extreme of the touch candle** before confirming. It intentionally does not generate stop-loss or profit-target levels. — search summary of [TradingView ICT 2022 Model](https://www.tradingview.com/script/YejmvDrr/)
- `[ICT]` via `[COMMUNITY]` (2022 mentorship notes): price runs BSL/SSL on a higher timeframe, a lower-timeframe MSS forms, then price fills an FVG. Where two gaps are stacked, let price trade to the lower one for a deeper entry. — search summary of [Scribd ICT Notes](https://www.scribd.com/document/686138475/ICT-Notes)
- `[COMMUNITY]` NQ Silver Bullet backtest specs vary:
  - (a) **limit order at the FVG edge nearest price**, stop beyond **candle 1** of the 3-candle pattern;
  - (b) stop **beyond the sweep wick**;
  - target = next liquidity pool.
  - Source: search summary of [wickcheck NQ 5m](https://wickcheck.com/backtests/ict-silver-bullet/), [nqreplay](https://nqreplay.com/strategies/ict-silver-bullet-backtest/), [ictkillzone](https://www.ictkillzone.com/ict-silver-bullet)
- `[COMMUNITY]` HTF maps: the MSS is significant only after HTF liquidity is taken, and OTE/premium-discount are used to locate entries in the dealing range. — sources as in §1 ([Scribd](https://www.scribd.com/document/686138475/ICT-Notes), [chartinglens](https://chartinglens.com/blog/ict-optimal-trade-entry-ote))

### Inferences
**[PROPOSAL] Codeable MTF model** (closed-bar; 1m data aggregated to 5m/15m/1h on ET clock boundaries; an HTF bar is visible only after it closes).

1. **1h map: bias and draw.**
   - `h1_trend` = the structure state from §1, with N=3 and close breaks.
   - `h1_dealing_range` = [last confirmed 1h swing low, last confirmed 1h swing high]. Position = premium or discount.
   - `DOL_long` = the nearest unswept BSL above price (1h EQH, PDH, PWH, London/Asia high, 1h swing high). `DOL_short` is the mirror.
   - Long allowed if `h1_trend = +1` **or** (a 1h SSL sweep in the last 3 1h bars **and** price in the 1h discount half). Short is the mirror.
   - Combine with the weekly bias tool: trade only with the bias label when confidence ≥ 40%, and size with its multiplier. The "neutral → both sides at 0.5×" variant is to be tested.
2. **15m map: POIs and trapped liquidity.**
   - POI_long = unmitigated 15m bullish FVGs/OBs (fvg_mitigation = CE: not yet traded through CE) located in the 1h discount half, plus the 15m SSL pools (EQL, Asia/London lows, PDL).
   - Keep the 5 most recent POIs per side and expire them after 96 bars (24 h).
3. **5m trigger** (inside `KZ_NY_AM` or `KZ_NY_PM`, or the SB windows only):
   - (a) **Sweep:** a 5m bar sweeps an SSL level from the 15m/1h map (§2 sweep rule) **or** trades into a 15m POI and wicks below its bottom.
   - (b) **MSS:** within 12 bars, a 5m close above the last confirmed 5m swing high (N=2) that preceded the sweep, with displacement (§1).
   - (c) **Entry FVG:** the first bullish 5m FVG created in the leg from the sweep low to the MSS bar (or within 2 bars after the MSS). It must be ≥ size filter.
   - (d) **Entry variants:**
     - E1: limit at the FVG **top (proximal edge)**;
     - E2: limit at **CE**;
     - E3: limit at the FVG edge, but only if the FVG lies inside the OTE (62–79%) of the sweep-low→MSS-high leg;
     - E4 (confirmation): after the touch, enter at the close of the first 5m bar that closes above the high of the touch bar (2022-model script style).
   - Cancel an unfilled order after `fill_timeout` bars (e.g. 6 bars = 30 min), at window end, or if price reaches 1R-equivalent toward target before the fill (missed trade).
   - (e) **Stop variants:**
     - S1: sweep extreme − 2 ticks;
     - S2: FVG candle-1 low − 2 ticks;
     - S3: FVG bottom − 0.1×ATR.
   - (f) **Target variants:**
     - T1: DOL (opposing liquidity);
     - T2: fixed 2R;
     - T3: 50% off at 1R or the first internal swing high, runner to DOL, stop to BE+buffer after partial (use the project's existing BE-buffer rule);
     - T4: time exit at window end + 30 min.
   - **Skip** if `DOL distance < 2 × stop distance` (min 2R).
   - (g) **Fill simulation on 1m:**
     - The limit fills if a 1m low ≤ limit price, starting at the bar **after** the FVG's candle-3 close.
     - If a 1m bar touches both stop and target, assume the stop first (conservative), consistent with the project's existing 1m tie handling.
     - Add slippage: 1 tick on stops, 0 on limits.
4. **Shorts:** mirror every rule (BSL sweep → bearish MSS → bearish FVG in premium).
5. **Daily caps** (proposal): at most 2 trades per window, at most 1 trade per swept level, and stop for the day after 2 losses.

### Gaps
- No primary-sourced ICT rule picks between edge, CE and OTE entry, or between sweep-extreme and FVG-candle-1 stops. All circulate as practitioner variants.
- ICT's "minimum handles" requirement for Silver Bullet targets on NQ could not be sourced; the search returned nothing on it.

---

## 5. Existing open-source codifications, parameters, and look-ahead pitfalls

### Takeaway
`smartmoneyconcepts` (Python) is convenient but **not causal as written**. Its swing, BOS/CHoCH, OB and liquidity functions use future bars or full-dataset statistics, and its signals are stamped at pivot or middle bars. LuxAlgo's Pine logic is closer to causal (close-crossover breaks, right-side-confirmed swings), but its pivots are still confirmed `len` bars late, and the HTF-levels code inspected uses `lookahead_on`. Any reuse must re-stamp events at their confirmation bar.

### Cited Findings
- `[CODE]` **smartmoneyconcepts default parameters:**
  - `fvg(join_consecutive=False)`
  - `swing_highs_lows(swing_length=50)`
  - `bos_choch(close_break=True)`
  - `ob(close_mitigation=False)`
  - `liquidity(range_percent=0.01)`
  - `previous_high_low(time_frame="1D")`
  - `sessions(session, start_time, end_time, time_zone="UTC")`
  - `retracements()`
  - Input: lowercase `open, high, low, close[, volume]`.
  - Source: [README](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/README.md)
- `[CODE]` **smartmoneyconcepts look-ahead points** (read from source; [smc.py](https://raw.githubusercontent.com/joshyattridge/smart-money-concepts/master/smartmoneyconcepts/smc.py)):
  1. `fvg` uses `shift(-1)` and stamps the FVG on the **middle candle**. It is knowable only one bar later.
  2. `swing_highs_lows` uses `high.shift(-L).rolling(2L)` (future L bars) and an alternation loop that removes swings based on later swings. It also **force-labels the first and last rows** as swings, which creates a fake swing at the live edge.
  3. `bos_choch` needs the *next* swing (itself L bars late) to classify. It stamps the signal at the broken swing's index and then **deletes signals that were never broken** or were superseded, using the full future series.
  4. `ob` searches the "last swing high index < current bar" from a swing array computed with future data. At bar *i* it may use a swing that would not be confirmed until *i+L*.
  5. `liquidity` scales tolerance by `max(high) − min(low)` of the **whole DataFrame**.
  6. `retracements` switches direction at swing pivot bars (future-confirmed).
- `[CODE]` **LuxAlgo SMC defaults:**
  - Swing `length = 50` (min 10); internal swings `5`.
  - OB filter `'Atr'` with `ATR(200)`; OB candidates exclude bars with range ≥ 2×ATR; show last 5 internal and 5 swing OBs.
  - EQH/EQL `Bars Confirmation = 3`, `Threshold = 0.1` (×ATR200).
  - FVG `Auto Threshold = true`, timeframe input (default chart TF), `Extend FVG = 1`.
  - Premium/discount bands 5% / 47.5–52.5% / 5%.
  - Source: [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[CODE]` LuxAlgo `swings(len)` confirms a pivot at bar t−len, so a structure level becomes breakable only `len` bars after the pivot. With length=50 on 5m that is ~4 h.
- `[CODE]` In the mirror inspected, PDH/PDL use `lookahead_on` without an offset. On historical bars this resolves to the current period's final H/L, a classic Pine repaint/leak, unless the display logic offsets it. — [LuxAlgo Pine mirror](https://raw.githubusercontent.com/glenr4/TradingScripts/HEAD/Pine%20scripts/Smart%20Money%20Concepts%20%5BLuxAlgo%5D.pine)
- `[CODE]` Other GitHub codifications found by code search (not reviewed in detail):
  - a Python translation of LuxAlgo SMC (`alvinng214/S1_Silver_Bullet`, not accessible: repository not enabled for this session);
  - a TypeScript port with `equalHighsLowsThreshold: 0.1` (`deepentropy/lightweight-charts-indicators`);
  - an `smc-ict-research` repo (`harshatangirala/smc-ict-research`).
  - Source: GitHub code search results in-session (no URLs fetched)

### Inferences
- **[PROPOSAL] Causal re-implementation rules:**
  - Every event row carries `event_time` (the bar where the condition became true on closed data) and `ref_time` (the pivot or anchor bar for drawing).
  - Backtests may act only at `event_time` or later.
  - Swings: `event_time = pivot + N bars`.
  - FVG: `event_time = candle 3 close`.
  - BOS/MSS: `event_time = breaking bar close`.
  - EQH: `event_time = confirm time of 2nd swing`.
  - HTF bars: visible from the first 1m bar after HTF close.
  - Volatility tolerances use rolling ATR, never full-sample range.
- A simple guard test: run detection on data truncated at time T and compare it to detection on full data restricted to events with `event_time ≤ T`. The two must be identical. Use this as a unit test for every detector.

### Gaps
- The LuxAlgo source was read from a third-party mirror (`glenr4/TradingScripts`) because tradingview.com was blocked. It may differ from the current TradingView version; the official script was not compared.
- No academic thesis that formally specifies SMC detectors was found. Only evaluation papers exist (§6).

---

## 6. Inherently subjective concepts, how to make them objective, and the existing evidence

### Takeaway
The subjective elements are "significant" swing/structure, "displacement", which OB/FVG is "the" POI, the draw on liquidity, and HTF "bias". Each can be made objective with fractal N, ATR-scaled thresholds, recency/location ranking and nearest-unswept-pool rules. Independent evidence on mechanical ICT/SMC rules is weak to negative. One SSRN study (G10 FX) found no edge as literally taught, and vendor NQ Silver Bullet backtests report sub-1 profit factors / negative R. Treat the model as an untested hypothesis with strict holdout.

### Cited Findings
- `[ACADEMIC preprint]` Mahadzva (SSRN), "Smart Money or Costly Folklore? A Systematic Evaluation of ICT/Smart-Money-Concepts Trading Rules in G10 FX":
  - Six mechanical rules on EURUSD, GBPUSD, AUDUSD and USDJPY, tested with walk-forward, bootstrap, permutation and holdout.
  - Reports **no evidence that ICT/SMC concepts work as literally taught**.
  - Exception: a **CHoCH confirmed by an FVG retracement did better when faded**.
  - The paper is dated ~July 2026 per the search snippet. It is not peer-reviewed and was not read in full here.
  - Source: [SSRN abstract 7430998](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7430998) (search summary)
- `[COMMUNITY]` A literature note says a Crossref search found no journal article testing these concepts, only two SSRN preprints. — search summary (secondary source; [StatOasis ICT backtest](https://statoasis.com/overfit/research/ict-backtest-what-survives) / [thortradecopier](https://thortradecopier.com/blog/does-ict-smart-money-concepts-work), attribution in the snippet unclear)
- `[COMMUNITY/vendor]` An NQ Silver Bullet backtest, "true to spec", **426 trades 2016–2026: 35.2% win rate, −0.010R average, −4.3R total before costs**. — [cemarketsolutions](https://cemarketsolutions.com/research/ict-silver-bullet-nq) (search summary)
- `[COMMUNITY/vendor]` Another ES/NQ test of 79 ICT setups reported NQ profit factors of **0.74, 0.66 and 0.77** across setups. The snippet's attribution is ambiguous between [quant4free](https://quant4free.com/analysis/ict-strategy-backtest/) and [dev.to](https://dev.to/moonthetrain/ict-trading-strategy-backtest-79-setups-on-es-and-nq-d4o). Other vendor tests: [EdgeLab 16-year NQ](https://edgelabtrading.com/blog/ict-silver-bullet-backtest/), [wickcheck 29 trades](https://wickcheck.com/backtests/ict-silver-bullet/), not read.
- `[COMMUNITY]` Indicatoredge tested SMC rules on 738 assets: none reliably beat buy-and-hold, and FVG showed −7.7% average alpha. StatOasis's daily-bar test found FVG performed well on some measures. — [indicatoredge](https://indicatoredge.io/smart-money), [StatOasis](https://statoasis.com/overfit/research/ict-backtest-what-survives) (search summary)
- `[ACADEMIC, weak]` An MJU (Thailand) journal paper builds an MT5 EA with FVG + premium/discount on XAUUSD H4 (1 year). An IJNRD preprint uses SMC features in ML. Both are small or methodologically weak. — [MJU OJS](https://ojs.mju.ac.th/ojs-system/en/article/view/428), [IJNRD](https://www.ijnrd.org/papers/IJNRD2411009.pdf)
- `[COMMUNITY]` "Sweep-and-reverse" descriptions match an enormous number of ordinary wicks. — [TradingView PO3 script page](https://www.tradingview.com/script/U2dRoPqn-PO3-AMD-Matrix/) (search summary)

### Inferences
**[PROPOSAL] Subjective concept → objective rule:**

| Subjective concept | Objective rule (parameter) | Default / grid |
|---|---|---|
| "Significant" swing | Fractal N per TF; optional min swing size ≥ m×ATR | 1h N=3, 15m N=3, 5m N=2; m ∈ {0, 0.5, 1.0} |
| Displacement | body ≥ k×ATR14, body/range ≥ 0.6, leg contains FVG | k ∈ {1.0, 1.25, 1.5} |
| Valid FVG | size ≥ max(2 ticks, f×ATR14); candle-2 close beyond candle-1 extreme | f ∈ {0.05, 0.1, 0.2} |
| FVG "respected" | mitigation mode ∈ {touch, CE, full}; dies on close beyond far edge → IFVG | CE |
| Order block | last opposite-close candle before displacement leg that broke structure; zone ∈ {body, range} | body; must have FVG |
| "The" POI | rank: (1) inside 1h discount/premium, (2) unmitigated, (3) most recent, (4) confluence count (FVG ∩ OB ∩ OTE) | top-1 per side |
| Equal highs/lows | ≥ 2 confirmed swings within tol = max(2 ticks, e×ATR) | e ∈ {0.05, 0.1, 0.2} |
| Liquidity sweep | breach ≥ 1 tick then close back inside within K bars; no acceptance (2 closes beyond +0.25 ATR) | K ∈ {1, 3} |
| MSS vs CHoCH | MSS = CHoCH **plus** prior sweep within W bars **plus** displacement | W = 12 (5m) |
| Draw on liquidity | nearest unswept opposing pool from a fixed list, ≥ 2R away | — |
| HTF bias | 1h structure state + 1h premium/discount + weekly bias label | — |
| Killzone | fixed ET windows (tz-aware, DST-safe) | §3 |

- Given the negative external evidence, the backtest should:
  - include costs (MNQ commissions + 1 tick of slippage on stops);
  - test the **faded** variant (per the SSRN finding on CHoCH+FVG);
  - keep a frozen holdout, consistent with the project's existing freeze/holdout gates;
  - report results per window (London / NY AM / SB AM / PM) and per weekly-bias confidence band, so the bias tool's value can be measured separately from the SMC trigger.
- The number of free parameters (N, k, f, e, K, W, entry/stop/target variants) is large enough that data-mining risk is high. Limit the grid and pre-register the default set above.

### Gaps
- Only search-summary access was available for the SSRN paper and the vendor backtests. Their exact rule specs, cost assumptions and sample periods were not verified.
- No peer-reviewed, index-futures-specific (NQ/ES) evaluation of ICT/SMC rules was found.
