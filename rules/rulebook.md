# rulebook.md — Brooks Swing Rules v0.5 (DRAFT, not frozen)

Instrument: **MNQ** · Chart: **5-min**, context **15-min** · Session traded: **09:30–11:30 ET** (Globex logged, not traded)

Source tags: **[B]** Brooks-stated · **[C]** community proxy · **[G]** my guess, to be tuned · **[U]** user rule

---

## 1. Context

| Item | Definition | Tag |
|---|---|---|
| EMA | EMA20 on 5-min close | [B] |
| HTF trend filter | 15-min close vs 15-min EMA20: above = long bias, below = short bias | [C] |
| ATR | ATR(14) on 5-min | [C] |
| Trend vs range | **Trend** if, over last 20 bars: ≤2 EMA crosses AND bar overlap ratio < 60%. **Range** if ≥4 EMA crosses OR overlap ≥ 66%. Otherwise **unclear**. Overlap ratio = mean over the 20 bars of (overlap of bar with prior bar ÷ bar range) | [G] |
| Always-in (proxy) | Long if last strong breakout was up AND price above EMA20; short if the reverse; else none | [C] |
| Key levels | Prior RTH high/low, Globex high/low, Asia high/low, London high/low, open of day | [B]/[C] |
| Overnight shape | Tight channel on 15-min overnight → expect range at open (lower trade score) | [B] |

## 2. Bar quality

| Measure | Formula | Strong bull bar | Tag |
|---|---|---|---|
| Close location | (C − L) / (H − L) | ≥ 0.67 | [C] |
| Body ratio | abs(C − O) / (H − L) | ≥ 0.50 | [C] |
| Size | (H − L) / ATR | 0.8 – 2.5 (above 2.5 = possible climax) | [G] |
| Signal bar | Trend bar in trade direction meeting close-location rule; not a doji (body ratio ≥ 0.50) | [B] |

Mirror for bear bars.

## 3. Setups (swing only in v0.1)

### S1 — H2 / L2 after a breakout (with-trend)
1. Strong breakout: ≥2 consecutive strong bars in one direction, total move ≥ 1.5 × ATR, closing beyond a 20-bar high/low. [C]/[G]
2. Pullback: price retraces, makes a lower high (H1 count = first bar whose high exceeds the prior bar's high), fails, then a second push → **H2**. [B]
3. Reset count if price closes beyond EMA20 on the wrong side or makes a new 20-bar extreme against the trend. [C]
4. Pullback depth ≤ 61.8% of breakout leg. [G]
5. Signal bar passes §2. HTF filter agrees. Context = trend. [B]/[C]

### S2 — Wedge / three-push reversal — **PAUSED (v0.5)**
1. Three pushes in one direction (pivots via ZigZag, threshold 1.0 × ATR). [C]
2. Pushes converge: third push extends less than second. [B]
3. Reversal signal bar (§2) after third push; **second entry** preferred. [B]
4. Prefer at a key level from §1. [C]

### S3 — Failed breakout
1. Price breaks a key level or 20-bar extreme by ≤ 0.5 × ATR. [G]
2. Within 3 bars, a strong bar closes back inside. [C]
3. Enter on stop beyond that reversal bar. [B]
4. Prefer when context = range. [B]

### 3b. ORB fade (paper trading, v0.11) — `orb_atr` in params.yaml
Long and short, 5-min closed bars, NY time. ATR = mean true range of the prior 14 completed RTH sessions.
1. Range = high/low of 09:30–10:00 (5m bars 09:30–09:55). No range-width skip. Range end moved from 10:10 to 10:00 in v0.11 (*user*).
2. Setup = a 5m bar trades **at least 0.06 × ATR** beyond the range high (or low) (*v0.10*); the first 5m bar that then **closes back inside** the range (the same bar counts) is the reclaim bar. Fade it: broke above → SHORT, broke below → LONG. Reclaim bars must close by 13:00. One order or position at a time; a side re-arms only after a new sweep.
3. Entry = limit at 65% of the reclaim bar's body (open–close, no wick), measured from its close back toward the broken edge. Cancel if not filled within 15 min or if price reaches the target first (*my default*).
4. Exits (*v0.10*): stop 0.02 × ATR beyond the sweep extreme (the highest high for a short / lowest low for a long, from the first sweep bar to the reclaim bar). Skip if that stop is under 0.05 or over 0.30 × ATR from entry. Target = 1.5 × the stop distance. No breakeven move, no other exit.
5. Size = 1 MNQ; skip if the stop costs more than $175 (paper only). One win and done; stop after 2 losses or −$240; flat by 15:50 (FOMC days 13:58, no entries after 13:30).
6. Checkpoint unchanged: after 60 trades continue only if average $/trade > 0, max drawdown better than −$1,500 and rule breaks ≤ 10%.
Evidence: `strategies/playbook_shared/16_orb_fade_refine.py` (V11). In-sample 2021–2024: 465 trades (≈115/yr), 38% wins, −$0.77/day, Sharpe −0.20, max DD −$2,211. Validation 2025–mid-2026: 171 trades, −$4.20/day, Sharpe −0.82, max DD −$2,381. Worse than v0.10 (10:10 range: +$2.71/day in-sample, −$0.75/day validation). A forward test with no edge.
Note: 1 MNQ only trades when the stop is ≤ 87.5 pts ($175); at high ATR many setups are skipped.

### 3c. Midday box breakout (EXPERIMENTAL paper setup, v0.12) — `midday_box` in params.yaml
Separate from the ORB fade; added at the user's request (2026-12-16) as a trend alternative. **It failed validation; paper only.**
1. Box = high/low of 11:00–12:00 ET (1m bars 11:00–11:59). Valid only if box width ≤ 0.20 × ATR(14 RTH).
2. Trigger = the first 5m bar from 12:00 that closes outside the box (above → long, below → short), closing by 15:00. One trade per day.
3. Entry = market at the next bar's open. Stop 1 tick beyond the far side of the box. Target = 1.5 × stop distance.
4. Size = 1 MNQ; skip if the stop costs more than $175. Only when flat (no ORB order or position) and the day is above −$240 (*my guess*). FOMC days: no entry after 13:30, flat 13:58; otherwise flat 15:50.
Evidence: `strategies/playbook_shared/17_midday_consolidation.py`. In-sample 2021–2024: 124 trades (≈31/yr), 49% wins, +$1.30/day, Sharpe 0.58, max DD −$517 (fragile: 0.22 ATR box → Sharpe 0.17). Validation 2025–mid-2026: 61 trades, 36% wins, −$4.06/day, Sharpe −1.42, max DD −$1,720.

## 4. Orders and exits

| Item | Rule | Tag |
|---|---|---|
| Entry | Stop order 1 tick beyond signal bar; cancel if not filled within 2 bars | [B]/[G] |
| Stop | 1 tick beyond the other end of signal bar; if stop > 1.5 × ATR, skip trade | [B]/[G] |
| S1 shallow-pullback stop | S1 only: if (breakout start → pullback extreme) ≥ 4 × (pullback extreme → leg extreme), stop goes 1 tick beyond the pullback extreme instead (1.5 × ATR skip still applies) | [U] |
| Target A | Fixed 3R | — |
| Target B (scale-out) | Half at 1R, stop to breakeven, rest at 3R or measured move | [B] |
| Measured move | Length of breakout leg projected from pullback end | [B] |
| Time stop | Close if neither target nor stop hit by 15:45 ET | [G] |
| S1 time exit | S1 only: exit at the close of the bar 2 h after entry (24 bars incl. entry bar) if still open | [U] |
| S1 stall scratch | S1 only: after more than 6 bar closes between stop and entry, exit at entry + 0.5 pt when price trades back through it; original stop stays | [U] |

## 5. Sizing (deterministic, `src/risk/sizing.py`)
- Contracts = floor(risk $ ÷ ((stop pts + 0.5 pt slippage) × $2))
- Default risk **$125**; range $100–150. [G]
- After 3 consecutive losses: halve risk until a winner. [G]
- Never risk more than 15% of current distance to MFFU floor. [G]
- Skip if 1 contract exceeds the risk budget.

## 6. Filters
- Trade window 09:30–11:30 ET; max 2 trades/day, stop after 2 losses. [G]
- News blackout: T−2 to T+2 min (FOMC, minutes, NFP, CPI); also skip 09:30 bar on CPI/NFP days. [MFFU]/[G]
- No trade if context = unclear (v0.1). [G]
- Flat by 15:55 ET. [MFFU]

## 7. Implementation notes (v0.1 baseline, code in `src/brooks/`)
- Timestamps are bar **open** times (UTC); a bar is usable only after it closes. 15-min HTF bias uses the last *closed* 15-min bar.
- S1 counting uses **bar highs** (H1 = first bar whose high exceeds the prior bar's high during the pullback). One H2 per breakout. Breakout stays live ≤ 30 bars [G].
- S2 uses a causal ZigZag (pivot confirmed only after a 1.0 × ATR reversal). Push 3 = lowest low since the last confirmed pivot high. Signal bar within 6 bars of push 3 [G]; every signal bar is logged with `entry_no` to study the second-entry rule. Stop = below the lower of signal bar and push 3.
- S3 references: 20-bar extreme plus prior RTH, Globex, Asia, London high/low.
- Simulator: stop-entry fills at max(entry, open) + slippage; stop first if stop and target hit in one bar; targets need a trade through.

## 8. Open questions
- Target for new methods (user, 2026-12-12, revised): win rate ≥ 55% at 1.5R after costs, on in-sample and validation, with enough trades (combined ≈ 1/day for the ≥100-holdout-trade gate). Earlier target: 60% at 2R.
  - Search 1 (2026-12-12), 2R, costs incl.: S1 wide (unclear context allowed) in-sample 20 trades 55% +0.61R → validation 6 trades 33% −0.27R (not confirmed; `allow_unclear` stays off). S3 failed breakout in-sample 441 trades 34% −0.05R (fails; validation not run). S1 v0.5 at 2R: in-sample 9 trades 56% +0.59R, validation 3 trades 67% +0.51R.
  - Search 2 (2026-12-12), opening-range setups (code: `detectors/opening_range.py`, `enabled: false`), 2R: OR1 opening reversal at key level in-sample 11 trades 55% +0.60R → validation 7 trades 14% −0.61R. OR2 OR-breakout pullback in-sample 147 trades 35% −0.03R (3R +0.10R) → validation 44 trades 30% −0.24R (3R −0.25R). Neither confirmed.
  - Search 3 (2026-12-12), target 55% at 1.5R. In-sample passes: S4 EMA20 second-leg trap (`detectors/ema_trap.py`, off) 39 trades 56% +0.37R (09:30–11:30 only; 09:30–15:00 +0.01R); S1 9 trades 67% +0.60R; OR1 11 trades 55% +0.33R. Validation: S4 20 trades 35% −0.15R (fails); OR1 7 trades 29% −0.32R (fails); S1 3 trades 67% +0.34R. All other setups negative at 1R/1.5R/2R in-sample. Only S1 has held up on both sets (12 trades total).
- S1 candidates from P1 grading: C4 adopted in v0.4; C1 (max pullback size) rejected as not robust; C2/C3 dropped (too subjective).
- S2 candidates from P1 grading, tested 2026-12-11 (params null = off). Full-bodied = body ≥ 70% of range.
  - W1 confirmation entry (flat EMA20 = moved < 0.3 ATR over 10 bars): exp −0.285 → −0.283R in-sample, −0.245 → −0.211R validation; removes trades, barely changes expectancy.
  - W2 take profit at 4.0 ATR (= 200 pts at the user's example) if before 3R: −0.285 → −0.279R in-sample, −0.245 → −0.253R validation. Literal 200 pts: worse.
  - W3 skip momentum (≥ 4 of 10 full-bodied bars into push 3 and push 3 > 2 ATR beyond EMA20): −0.285 → −0.300R in-sample, unchanged validation.
- **S2 has negative expectancy as written:** in-sample 171 trades, 23% wins, −0.29R/trade; validation 48 trades, −0.25R. It loses in every subgroup (regime, HTF side, long/short, key level). Needs a redesign or removal decision.
  - Target test 2026-12-12 (costs incl.): exp/trade in-sample vs validation — 3R −0.285/−0.245; 2R −0.185/−0.150; 1R −0.123/−0.191; scale-out (half 1R, BE, rest 3R/MM) −0.188/−0.118. All negative, also under 2-tick slippage and without the top 2 trades. 1R wins 46% in-sample / 42% validation: below break-even before costs.
- S1 is rare (9 filtered setups in 4 years in-sample after v0.2). Revisit in P3: allow unclear context for S1 (≈25) and/or pullback depth 75% (≈16). (to settle during labeling)
- Exact H1/H2 counting variant (bar high vs swing high).
- ZigZag threshold for wedges (0.75 vs 1.0 × ATR).
- Whether to trade S2 against the HTF filter.
- Whether Globex high/low tests add edge.
