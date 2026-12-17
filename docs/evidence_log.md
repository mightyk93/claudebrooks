# Evidence log: Brooks swing advisor (MNQ / MFFU Pro 50K)

Status date: **2026-12-12**. Rules: **v0.5**. Decision: **option C** (see §8): no tradable system yet; the project continues as an alert/journal advisor, and no evaluation fees should be spent on the current rules.

Every number below was produced by the scripts in `strategies/*/research/` (per strategy; see `strategies/README.md`) (numbered in order) on the data described in §1, with costs included ($1.20 round-turn per contract + 1 tick slippage per side on stop orders unless noted). "R" = multiples of the planned risk per trade. "Exp" = expectancy per trade.

## 1. Data and method

| Item | Detail |
|---|---|
| Source | Databento GLBX.MDP3, schema `ohlcv-1m`, parent symbol `MNQ.FUT`, 2021-01-01 → 2026-12-11. All files verified against Databento's sha256 manifest. |
| Series | Continuous front month: spreads dropped; front month for a day = outright with the most volume the prior day, never rolling back; difference back-adjusted. 22 quarterly rolls, all in expiry week. |
| In-sample | 2021-01-04 → 2024-12-31 (1,031 RTH days). Used to build, label and tune. |
| Validation | 2025-01-01 → 2026-06-30 (384 RTH days). Used to confirm or reject candidates. |
| Holdout | 2026-07-01 → 2026-12-10. Written to `data/holdout/` and **never opened, plotted or summarised**. |
| Chart / session | MNQ 5-min, 15-min bias; traded window 09:30–11:30 ET unless stated; flat before the close and before early closes. |
| Calendars | CME early closes (observed + rule); FOMC and minutes (federalreserve.gov); CPI and NFP (ALFRED/FRED, 8:30 ET, side releases excluded after checking 8:30 bar ranges). |
| Look-ahead | Every detector passes the truncation and future-shock tests in `tests/test_lookahead.py` (32 tests passing). |

**Caveat that applies to everything below:** the validation set was used as the selection test many times (each failed candidate was rejected on it). It is no longer a clean test. Only the holdout is, and it can be used once.

## 2. Rule versions

| Version | Change |
|---|---|
| 0.1 | Baseline rulebook from the research report. |
| 0.2 | Regime thresholds recalibrated (trend overlap < 0.60, range ≥ 0.66): the old 0.50 gave "trend" on 0.4% of RTH bars. |
| 0.3 | S1 exits: 2 h time exit; scratch at entry + 0.5 pt after > 6 closes between stop and entry. |
| 0.4 | S1 stop beyond the pullback extreme when (breakout start → pullback extreme) ≥ 4 × pullback (C4). C1 rejected. |
| 0.5 | S2 wedge paused; per-setup enable flags. |

## 3. Results by setup (target noted; in-sample / validation)

### S1 H2/L2 after breakout (rules v0.4; the only setup positive on both sets)
| Target | In-sample | Validation |
|---|---|---|
| 3R | 9 trades, 56% wins, +0.78R, +7.0R total | 3 trades, 67%, +0.84R, +2.5R |
| 2R | 9, 56%, +0.59R | 3, 67%, +0.51R |
| 1.5R | 9, 67%, +0.60R | 3, 67%, +0.34R |
- Only **12 trades in 5.5 years** (about 2 a year). Without the top 2 trades the validation result turns negative (−0.63R).
- Exit rules (v0.3): 2 h exit roughly neutral (+0.9R over 36 trades across both windows); the scratch rule never triggered.
- C4 (v0.4): +7.4R → +9.5R in-sample + validation; all of the gain in-sample.
- C1 (skip pullbacks > 3.0 ATR): rejected; helped only the trade it was fitted to, −2.0R when the window was widened.
- **S1 wide** (unclear context allowed): in-sample 20 trades 55% +0.61R (2R) → validation 6 trades 33% −0.27R. Rejected.

### S2 wedge (paused in v0.5)
| Target | In-sample (≈171 trades) | Validation (48 trades) |
|---|---|---|
| 3R | 23% wins, −0.285R, −48.8R | 21%, −0.245R, −11.8R |
| 2R | 31%, −0.185R | 29%, −0.150R |
| 1R | 46%, −0.123R | 42%, −0.191R |
| Scale-out (half at 1R, BE, rest 3R) | 46%, −0.188R | 42%, −0.118R |
- Negative in every subgroup (regime, long/short, with/against 15-min bias, key level) and under 2-tick slippage.
- User-suggested filters W1 (confirmation entry), W2 (take profit at 4 ATR / 200 pts) and W3 (skip momentum) did not improve expectancy (−0.28 to −0.30R in-sample).
- A bug (key-level flag never set) was found and fixed; it did not change the conclusion.

### S3 failed breakout (never graded by the user; deferred)
In-sample only, 09:30–11:30: 1R 454 trades 48% −0.08R; 1.5R 447 trades 36% −0.13R; 2R 441 trades 34% −0.05R; 3R 433 trades 25% −0.15R. About 0.43 trades a day, no edge. Not run on validation.

### OR1 opening reversal at a key level (code kept, off)
| Target | In-sample | Validation |
|---|---|---|
| 1.5R | 11 trades, 55%, +0.33R | 7 trades, 29%, −0.32R |
| 2R | 11, 55%, +0.60R | 7, 14%, −0.61R |

### OR2 opening-range breakout pullback (code kept, off)
In-sample: 1R 147 trades 52% +0.01R; 1.5R 41% −0.03R; 2R 35% −0.03R; 3R 33% +0.10R. Validation: 2R 44 trades 30% −0.24R; 3R 25% −0.25R.

### S4 EMA20 second-leg trap (code kept, off)
| Window | In-sample, 1.5R | Validation, 1.5R |
|---|---|---|
| 09:30–11:30 | 39 trades, 56%, +0.37R (passed) | 20 trades, 35%, −0.15R (failed) |
| 09:30–15:00 | 149 trades, 43%, +0.01R | not run |

## 4. User grading (labels/labels.csv)
- S1 (9 setups): 4 A, 4 B, 1 bad. All 4 A's won; all 5 B/bad lost. The user's notes produced candidates C1–C4; C4 was adopted, C1 rejected, C2/C3 dropped by the user as too subjective.
- S2 (10 setups): 1 A+, 3 A, 4 B, 2 bad. Grades did not track outcome (an A lost, two B's won, a bad made money), so the grading judged the pattern rather than the result. Notes became W1–W3, none of which helped.
- S3, OR1, OR2, S4 were not graded.

## 5. Targets used
1. Original: win rate ≥ 60% at 1:2 after costs (+0.80R per trade). Not met by anything on both sets.
2. Revised 2026-12-12: win rate ≥ 55% at 1.5R after costs (+0.375R per trade), with enough trades (≈ 1 a day combined for the ≥ 100-holdout-trade gate). Only S1 passes on both sets and it has 0.01 trades a day.

## 6. Go / no-go gate (skeleton.md) status
| Gate | Status |
|---|---|
| Holdout expectancy ≥ +0.15R per trade after costs | Not testable: holdout untouched, and the candidate (S1) has too few trades. |
| ≥ 100 holdout trades | Fails: S1 trades ≈ 0.01 per day, ≈ 1–2 in the 115-day holdout. |
| Pro 50K Monte Carlo pass odds ≥ 60% | Not meaningful with 12 trades. |
| Paper-trading consistent with backtest | Not started. |
**Result: no-go. Do not buy the Pro 50K evaluation on these rules.**

## 7. Process incidents
- The Google Drive copy of the Databento zip was corrupted (≈131 MB of zeroed data inside the CSV; bad CRC and checksum). Discarded; the job was re-downloaded from Databento and verified.
- A Databento API key was pasted into the chat. It must be rotated. It is not stored in the repo, the scripts or the environment.
- BLS blocked automated downloads; its dates came from FRED/ALFRED instead.
- Environment network allow-list was widened for Google Drive, Databento, bls.gov, federalreserve.gov, FRED and ALFRED; remove them if no longer needed.

## 8. Decision: option C (2026-12-12)
The user chose to stop searching for new setups and keep the tool as an alert and journaling advisor.

**Stated goal (user, 2026-12-12):** intraday trading on the MFFU Pro 50K, generating small wins of about $100–300 on almost every trading day; not tied to a fixed reward-to-risk ratio.

What the evidence says about that goal:
- A trade-level win rate is also the daily win rate if you take one trade a day. At 1R targets the best large-sample win rates measured were 46–52% (S2, S3, OR2); the only results above 60% are the 9-trade and 12-trade samples above.
- "Almost every day a win" needs a win rate near 70–80% or more. That is only possible with targets much smaller than the stop, so one loss erases several wins. On a $2,000 EOD trailing floor the loss size is capped by the stop, but the arithmetic still needs an edge that has not been found.
- Small steady wins do suit the Pro 50K's consistency rule (no single day above 50% of evaluation profit); they do not by themselves create an edge.
No rule was changed to chase this goal. A future attempt should be framed as a hypothesis (small targets, high win rate, loss capped by the stop), tested on in-sample first, confirmed on validation, then frozen before the single holdout run.

## 9. Open items
- Rotate the Databento key.
- If search resumes: more instruments for the same S1 rules (MES/MYM/M2K, MNQ before 2021) is the only route that adds trades without new rules.
- The holdout (2026-07-01 → 2026-12-10) is untouched and should only be opened once, after a rulebook freeze, when the user says "run holdout".

## TRAMA / Heikin-Ashi feasibility scan (user's Drat material), in-sample 2021–2024 only

Script: `strategies/08_trama_feasibility.py` (exploratory; not a rule). Costs: 1-tick slippage on stop fills,
$1.20 RT. Sizing $125 risk, max 30 micros. Max 2 trades and 2 losses per day. RTH entries 09:35–15:00 ET.

| Variant | TF | Trades/day | Win % | Avg R net | $/RTH day | Days ≥ $100 | Losing days |
|---|---|---|---|---|---|---|---|
| A HA doji → nearest TRAMA | 1m | 1.99 | 53.7 | −0.17 | −35 | 13.7% | 60.1% |
| A HA doji → nearest TRAMA | 5m | 1.77 | 52.5 | −0.16 | −29 | 13.6% | 58.0% |
| A′ same, target ≥ 1R | 1m | 2.00 | 31.0 | −0.23 | −49 | 19.8% | 57.5% |
| A′ same, target ≥ 1R | 5m | 1.59 | 32.1 | −0.15 | −23 | 23.9% | 59.3% |
| B quick reversal → TRAMA50 | 1m | 1.77 | 51.8 | −0.04 | −9 | 17.1% | 53.4% |
| B quick reversal → TRAMA50 | 5m | 0.62 | 56.2 | −0.04 | −3 | 7.8% | 45.5% |
| B2 second breakout of TRAMA20 | 1m | 1.46 | 52.2 | −0.04 | −7 | 17.6% | 52.9% |
| B2 second breakout of TRAMA20 | 5m | 0.32 | 57.3 | −0.08 | −3 | 3.3% | 43.6% |

Result: no variant is positive after costs. B/B2 are near break-even (≈ −0.04R), i.e. the edge roughly equals costs.
Not tested (not codable as written): OB+, SSL/BSL, breaker blocks, FVG, premium/discount zones, "zone importance".
Pages 20–30 (options chain) are not applicable to MNQ futures.

## Setup B + 200 TRAMA filter; order block and SSL/BSL setups (in-sample 2021–2024, fixed 10 MNQ)

User changed the goal to $50–200/day at a fixed 10 MNQ (= 1 NQ). Script: `strategies/09_trama_filter_ob_liquidity.py`
(definitions in the docstring). Exploratory only; params.yaml/rulebook unchanged. Costs: 1-tick stop slippage, $12 RT for 10 micros.

| Variant | TF | Trades/day | Win % | Avg $/trade | $/day | Median risk $ | Days ≥ $50 | Losing days | Max DD $ |
|---|---|---|---|---|---|---|---|---|---|
| B baseline | 5m | 0.91 | 60.9 | −25 | −23 | 965 | 37.0% | 28.2% | −42,130 |
| **B + close > TRAMA200** | 5m | 0.13 | 70.8 | **+48** | **+6** | 1,128 | 7.5% | 3.4% | −3,666 |
| B + TRAMA200 rising | 5m | 0.13 | 69.2 | +46 | +6 | 1,102 | 7.5% | 3.7% | −4,529 |
| C1 SSL sweep + TRAMA20 | 5m | 0.98 | 53.1 | −53 | −52 | 662 | 31.1% | 34.5% | −61,831 |
| C2 SSL sweep + OB + TRAMA20 | 5m | 0.30 | 58.4 | −29 | −9 | 725 | 12.8% | 11.1% | −15,396 |
| B baseline | 1m | 1.86 | 52.6 | −14 | −26 | 520 | 43.6% | 49.9% | −40,967 |
| B + close > TRAMA200 | 1m | 0.37 | 58.2 | −13 | −5 | 515 | 15.5% | 11.8% | −13,878 |
| B + TRAMA200 rising | 1m | 0.40 | 54.0 | −30 | −12 | 460 | 15.8% | 14.9% | −19,766 |
| C1 SSL sweep + TRAMA20 | 1m | 1.97 | 51.6 | −33 | −66 | 380 | 44.3% | 51.4% | −70,416 |
| C2 SSL sweep + OB + TRAMA20 | 1m | 1.19 | 53.0 | −11 | −13 | 315 | 35.6% | 35.8% | −23,489 |

Findings: only B + 200 TRAMA on 5m is positive (130 trades in 4 years, ~1 every 8 trading days). At 10 MNQ its
median stop risk ($1,128) exceeds half the MFFU $2,000 trailing drawdown and its max DD ($3,666) would fail the account.
The order block filter improves the sweep setup (C1 → C2) but C2 is still negative. Validation not run yet.

## B + 200 TRAMA on validation; LuxAlgo-style order block (script `strategies/10_b200_validation.py`)

Sizing per user: 10 MNQ if stop ≤ 15 pts, else 2 MNQ ("cap15_2mnq"); strict skip > 15 pts also shown.

| Run | Trades | Win % | Avg $/trade | $/day | Max DD $ | Worst trade $ |
|---|---|---|---|---|---|---|
| B200 in-sample, flat 10 MNQ | 130 | 70.8 | +48 | +6.0 | −3,666 | −2,047 |
| **B200 validation, flat 10 MNQ** | 51 | 64.7 | **−156** | **−20.7** | −12,406 | −4,342 |
| B200 in-sample, cap15 → 2 MNQ | 130 (129 at 2 MNQ) | 70.8 | +8 | +1.0 | −733 | −409 |
| **B200 validation, cap15 → 2 MNQ** | 51 (50 at 2 MNQ) | 64.7 | **−34** | **−4.6** | −2,639 | −868 |
| B200 skip stops > 15 pts | 1 (IS) / 1 (val) | — | — | — | — | — |
| C2 LuxAlgo-style OB, in-sample, cap15 → 2 MNQ | 346 | 58.4 | −20 | −6.7 | −7,750 | −671 |

Result: **B + 200 TRAMA fails validation** (win rate holds at ~65% but losers are much larger than winners).
Only 1 of 130 in-sample trades had a 5m stop ≤ 15 pts, so the 10 MNQ tier almost never applies on 5m.
Validation max DD (−$2,639 even at 2 MNQ) exceeds the MFFU $2,000 trailing drawdown.
LuxAlgo-style OB (lowest-low candle of the leg before the break) is worse than "last down candle".

Definition check against the PDF: it never defines OB, SSL/BSL; it points to LuxAlgo "Smart Money Concepts" and
"ICT Concepts" indicators (p.15). The +OB/BOS chart examples (p.18–19) match setup C2's sequence
(sell-off into OB → BOS → close above 20 TRAMA). LuxAlgo marks liquidity with equal highs/lows; our SSL uses
swing lows + prior-day low + overnight low. LuxAlgo source could not be fetched (host not allowed); its OB rule is from memory.

## User's MFFU 50K Pro MNQ playbook: 15m ORB + VWAP/21 EMA pullback (in-sample 2021–2024)

Details and full tables: `strategies/playbook_orb_15m/`, `strategies/playbook_vwap_ema21_pullback/`. Script:
`strategies/playbook_shared/11_playbook_backtest.py`. Fixed 3 MNQ, NY time, 1-minute fills, 1 win and done, 2-loss stop.
- ORB option A with candle-based stops (skip if > 20 pts): 130 trades in 4 years (338 signals skipped for wide stops),
  38–43% wins, +$0.5 to +$1.6 per day. Fixed-stop version: ~460 trades, roughly break-even (−$0.2 to +$1.5/day).
- ORB option B (retest): negative in all six variants.
- VWAP + 21 EMA pullback: ~1,100–1,500 trades, 30–35% wins, about −$17 to −$19 per day. Clearly negative.
- Playbook combined: −$15.6/day, max DD −$15,804; MFFU 60-day Monte Carlo 0% pass, 35% fail.
- 10:00 news days are a rule-based ISM approximation (1st and 3rd business day); JOLTS/UMich not covered.
Not run on validation.

## Playbook v2 in-trade management (in-sample 2021–2024)
Script `strategies/playbook_shared/12_playbook_v2_management.py`; tables in the two playbook strategy READMEs.
- Full v2 (1 MNQ probe, +2 at +10, blended stop, BE at +20, 15-min kill) cuts the sum of losing days by ~70% but
  wins only 9% of trades; ORB goes from +$1.51 to −$1.52/day. The blended-stop step causes it.
- Best ORB variant: 3 MNQ + breakeven at +20 + 15-minute kill switch: +$3.21/day, max DD −$1,616 (v1 −$2,305), worst day −$129.
- VWAP stays negative under every management variant (best: scale-out −$12.3/day).
- MFFU 60-day pass odds ~0% for all ORB variants. Not run on validation.
- **Validation (2025–2026H1):** ORB 3 MNQ + BE + kill: 48 trades, 27% wins, −$3 total (break-even), max DD −$670;
  v1 baseline −$347. Only 0.13 trades/day because the fixed 65-pt range filter passes 21% of 2025 days and 4% of 2026 days
  (median opening range 94 and 132 pts). Fixed-point rules do not scale with volatility. Not a tradable edge.

## ORB rebuilt in ATR units (in-sample 2021–2024)
Script `strategies/playbook_shared/13_orb_atr.py`; table in `strategies/playbook_orb_15m/README.md`.
Candidate (range 0.27 / stop 0.08 / target 0.16 daily ATR, BE + 15-min kill, ~$120 risk): 491 trades, 26.7% wins,
−$0.62/day, max DD −$2,269. All five one-step sensitivity rows negative (−$0.29 to −$4.37/day). No edge; not taken to validation.

## 2026-12-13 — ORB ATR: stop size vs risk cap (in-sample 2021–2024)
Why: at late-2026 volatility (ATR ≈ 860 pts) the v0.6 stop (0.08 ATR ≈ 69 pts) makes 1 MNQ risk ≈ $138 > $125 cap → size 0, no trades.
Script: `strategies/playbook_shared/14_orb_atr_sizing.py`. Target 2× stop, BE at 1× stop, other v0.6 rules unchanged.
In-sample ATR: median 245, p90 372, max 552 — current ATR is outside the tested range.

| risk cap | stop 0.04 | stop 0.05 | stop 0.06 | stop 0.08 (v0.6) |
|---|---|---|---|---|
| $125 | −$4.96/day, DD −$5,253 | −$3.15, −$4,325 | −$2.87, −$3,296 | **−$0.62, −$2,269** |
| $150 | −$5.16, −$5,439 | −$3.69, −$5,070 | −$3.56, −$4,057 | −$0.96, −$3,064 |
| $200 | −$5.16, −$5,439 | −$3.87, −$5,070 | −$4.61, −$5,093 | −$2.71, −$4,306 |

Result: tighter stops and bigger caps are both worse. No variant has an edge. No rule change.

## 2026-12-13 — User ICT FVG Silver Bullet (in-sample 2021–2024)
Script `strategies/user_ict_fvg_silver_bullet/backtest.py`, hash db9c0b156c; table in its README.
Base: 313 trades, 38% wins, −$12.8/trade, PF 0.78, −$4,000, max DD −$4,212. Chop exit closes 55% of trades.
All variants negative (best: CE entry + no chop exit, PF 0.94). No edge.
**Validation (2025–2026H1, run on user request, same config):** 107 trades, 36% wins, −$19.0/trade, PF 0.73, −$2,029,
max DD −$2,961. All six variants negative (best CE entry PF 0.84). Rejected. Holdout untouched.

## 2026-12-13 — Uniform metrics for all 13 tested strategies
Script `strategies/_cross_strategy/metrics/strategy_metrics.py` (reuses each strategy's own code), output `strategy_metrics.json`.
Same day universe (1,031 in-sample / 384 validation RTH days), net of each test's costs. All headlines reproduced within 5%.
Validation only for strategies already run there. Brooks R → $ with rulebook sizing (floor($125 / stop $), min 1 MNQ). Holdout untouched.
Only positive-on-both-splits row: Brooks S1 (12 trades in 5.5 years). Table in README and on the cockpit's Strategies tab.
Update (same day, user choice): ORB ATR row now at the v0.8 paper risk $175 (491 trades, −$5.32/trade, max DD −$4,273, Sharpe −0.39); $125 kept as a side note. Added best_trade_usd.

## 2026-12-13 — Sharpe refinement per docs/mnq_sharpe_guideline.md (in-sample walk-forward)
Strategies with ≥ 100 trades/yr: orb_atr ($175), orb_fixed, vwap_ema21, drat_a, brooks_s3. Each: ≤ 60 pre-registered configs
(time of day, FOMC/CPI/NFP-day filter, prior-day ATR-percentile filter, daily EMA20 trend filter, stop/target), chosen on 2021–22,
tested on 2023 and 2024 without re-tuning, ±10% nudges, doubled slippage. Validation gate: walk-forward test mean Sharpe ≥ 1.0.

| Strategy | Baseline Sharpe | Best walk-forward pick (in-sample Sharpe) | Test-year mean Sharpe | Validation |
|---|---|---|---|---|
| orb_atr | −0.39 | stop 0.10 / target 0.20 ATR (−0.17) | +0.13 | not run |
| orb_fixed | +0.53 | news + low-vol filter, 51 tr/yr, fails 100/yr floor (+0.54) | +0.08 | not run |
| vwap_ema21 | −1.98 | 10:00–14:00, news + trend, 15/30 pts (−0.84) | −1.26 | not run |
| drat_a | −4.22 | news + trend + TRAMA200 + min stop (−1.29) | −1.07 | not run |
| brooks_s3 | −0.90 | 1R, 09:35–15:00, news filter (−0.93) | −1.63 | not run |

No config reaches Sharpe 1.0; no rule change proposed. Details in each strategy's refine_sharpe/REFINE_SHARPE.md. Holdout untouched.

## 2026-12-15 — ORB fade v0.9, user rules (in-sample 2021–2024)
Script `strategies/playbook_shared/15_orb_fade_v09.py`, config hash 309082058f, 1,016 days, ATR median 245, $175 risk.
Rules fixed by the user before the run; the 15-min limit cancel is my default.
- BASE: 865 trades (214/yr), 42% wins, −$3.22/trade, −$2.74/day, PF 0.96, RR 1.33, Sharpe −0.25, max DD −$6,122.
  By year: 2021 +$955, 2022 −$911, 2023 −$270, 2024 −$2,560. Shorts −$2,103, longs −$683.
- 2-tick slip: −$3.41/day. v0.8 (same split, $175): −$2.66/day, 491 trades.
- Filters tried (7, so treat any winner as weak evidence): range > 0.50 ATR skip −$5.07/day; range > 0.35 ATR skip −$0.92/day (68/yr);
  range < 0.15 ATR skip = base; **sweep ≥ 0.03 ATR beyond the edge +$1.79/day, Sharpe 0.18, 164/yr**; reclaim within 3 bars −$1.98;
  skip news days −$4.38; setups only to 11:30 −$3.40.
- At today's ATR (~800) the 1.5R stop is ~120 pts = $240 for 1 MNQ, over the $175 cap: size 0. Not validated; holdout untouched.

## 2026-12-15 — ORB fade v0.9 refinement: Sharpe, drawdown, stop placement
Script `strategies/playbook_shared/16_orb_fade_refine.py` (grid 3a8834d475, 324 variants; fit 2021–22, test 2023–24).
- Stop check: the v0.9 fixed 1.5R stop sat inside the fake-out's extreme (a price already traded) on 18% of 1,219 setups.
- Ranked by FIT Sharpe, winners failed in TEST (e.g. FIT 1.83 → TEST −0.49). Ranked by the weaker half instead, one family
  stays positive in both: stop 0.02 ATR beyond the sweep extreme, target 1.5× stop, minimum sweep 0.03–0.06 ATR.
- Candidate (declared before validation): sweep ≥ 0.06 ATR, stop extreme + 0.02 ATR (skip if < 0.05 or > 0.3 ATR), target 1.5× stop,
  no BE move, 1 MNQ (skip if > $175), rest as v0.9. In-sample: 403 trades (100/yr), 45% wins, +$2.71/day, Sharpe 0.81,
  max DD −$883, all four years positive; 2-tick slip Sharpe 0.78. Sensitive to the stop buffer (0.01 / 0.03 → Sharpe 0.64 / 0.45)
  and the 65% body (0.5 / 0.8 → 0.34 / 0.41).
- Validation 2025–mid-2026 (one run, config 4144ac4835): candidate 139 trades, −$0.75/day, Sharpe −0.16, max DD −$1,640
  (2025 +$696, 2026 −$971) vs v0.9 −$10.60/day, Sharpe −1.11, max DD −$4,540. Better than v0.9, still no edge. Holdout untouched.
- Adopted as rules v0.10 (user, 2026-12-15) after a second check: the stop change alone (keep 4R target, +2R → +0.5R BE,
  risk-sized up to 3) was worse than v0.9 in-sample: 754 trades, 32% wins, −$5.32/day, Sharpe −0.47, max DD −$9,658.
  Stop fix + 1.5× target + 1 MNQ without the 0.06 push filter: Sharpe 0.16, max DD −$1,200.

## 2026-12-15 — ORB fade: range 09:30–10:00 and TP at 80% across the range (user proposal)
`16_orb_fade_refine.py`, everything else v0.10. In-sample / validation:
- v0.10 (10:10 range, TP 1.5× stop): +$2.71 / −$0.75 per day, Sharpe 0.81 / −0.16, max DD −$883 / −$1,640.
- 10:00 range only: −$0.77 / −$4.20 per day, Sharpe −0.20 / −0.82, max DD −$2,211 / −$2,381 (2022–24 all negative).
- TP 80% across the range only: +$0.81 / −$8.95 per day, Sharpe 0.18 / −1.53 (win rate 27%).
- Both: −$0.21 / −$10.37 per day, Sharpe −0.05 / −1.60, max DD −$3,163 / −$4,596. TP 50/70/90% also negative.
- User adopted the 10:00 range only as rules v0.11, knowing it tested worse.

## 2026-12-16 — Midday consolidation breakout (user idea from a cockpit chart), not adopted
Script `strategies/playbook_shared/17_midday_consolidation.py` (grid 066c38287f + wider box grid). Box = 11:00–11:59 high/low;
trigger = first 5m close outside it from 12:00; market entry next 1m bar; stop 1 tick beyond the far side; 1 MNQ, $175 cap.
- 11:00–12:00 box width / ATR(14): median 0.31 (10th–90th pct 0.18–0.53). A box ≤ 0.10 ATR never occurs; ≤ 0.15 is rare.
- User's picture (box sitting on the OR high/low edge, close beyond OR, target = session low + ATR / high − ATR):
  7–26 trades/yr; Sharpe negative in 2021–22, positive in 2023–24 (trend years) — inconsistent.
- Most consistent in-sample (ranked by the weaker half): box ≤ 0.20 ATR, any side, target 1.5× stop, signals to 15:00:
  124 trades (31/yr), 49% wins, +$1.30/day, Sharpe 0.58 (fit 0.56 / test 0.62), max DD −$517. Fragile: box 0.22 ATR → Sharpe 0.17.
- Validation 2025–mid-2026, one run (config 8eab705c5a): 61 trades, 36% wins, −$4.06/day, Sharpe −1.42, max DD −$1,720.
  Fails validation. No rule change.

## Rules v0.13 clean slate (2026-12-17)
All strategies above were removed (user decision: no edge after costs, validation too strict for any candidate tried). Code at branch `claude/rules-v0.12`. New engine (`docs/backtest.md`): 1m tie-break, breakeven + cost buffer, all-in sizing min($150, floor ÷ 12) max 3 MNQ, recovery martingale (evaluation backtest only), 10,000-path 5-day block-bootstrap Monte Carlo.

Random baseline (test strategy, signal probability 0.04 per closed 5m bar, random side, fixed 3R), new engine:

| Split | Trades | Win | Net R/trade | Without top 2 | 2-tick | PF | Max DD R | Avg hold | MC pass normal / recovery |
|---|---|---|---|---|---|---|---|---|---|
| In-sample 2021–24 | 233 | 26% | −0.013 | −0.039 | −0.034 | 0.98 | — | 46 min | 0.03% / 0.07% |
| Validation 2025–26H1 | 100 | 32% | +0.168 | +0.111 | +0.154 | 1.24 | −15.3 | 59 min | 0.06% / 3.5% |

Random entries scored +0.17R on validation by luck: the in-sample and Monte Carlo checks of the validation gate are what reject it. With $150 all-in risk, ~65% of baseline trades are skipped (stop too wide for 1 MNQ at current volatility), and normal sizing almost never reaches +$3,000 within 60 trading days.
