# Playbook — 15-minute opening range breakout (user's MFFU playbook)

**Status:** research only, in-sample. Small positive with candle-based stops, but too few trades for the daily goal.

**Definition tested:** range = 09:30–09:45 ET high/low (skip if > 65 pts); first 5m close beyond the range on bars closing 09:50–11:00.
A = enter at the next open. B = wait ≤ 6 bars for a 5m bar that touches the broken line and closes back beyond it.
Stop = max(S, beyond the signal candle), skip if > 20 pts ("fixed" = S only). Target T pts. Fixed 3 MNQ, 1 win and done,
stop after 2 losses, no entries on 10:00 ISM signals, FOMC-day flat 13:58. Costs: 1-tick slip, $1.20 RT/micro.

In-sample 2021–2024 (997 RTH days):

| Variant | Trades | Skipped (stop > 20) | Win % | $/trade | $/day | Days ≥ $150 | Max DD |
|---|---|---|---|---|---|---|---|
| A 15/30 | 130 | 338 | 40.8 | +10.5 | +1.37 | 4.9% | −1,078 |
| A 20/40 | 130 | 338 | 38.5 | +12.3 | +1.60 | 4.4% | −1,543 |
| A 15/25 | 130 | 338 | 43.1 | +4.1 | +0.54 | 0% | −1,243 |
| A 15/30 fixed | 462 | 0 | 34.8 | −0.5 | −0.23 | 14.0% | −2,368 |
| A 20/40 fixed | 463 | 0 | 35.6 | +3.3 | +1.51 | 14.1% | −2,305 |
| A 15/25 fixed | 457 | 0 | 39.6 | +0.5 | +0.25 | 0% | −2,893 |
| B 15/30 / 20/40 / 15/25 | 129 | 61 | 30–36 | −15 to −4 | −1.9 to −0.5 | ≤ 4.2% | ≤ −2,071 |
| B fixed (all three) | 189 | 0 | 31–36 | −10 to −3 | −2.0 to −0.5 | ≤ 6.3% | ≤ −2,017 |

MFFU 60-day Monte Carlo: ~0% pass for every ORB variant (mostly timeouts: too few winning days to reach $3,000).
Script: `strategies/playbook_shared/11_playbook_backtest.py`.

## v2 in-trade management (playbook v2 "loss reduction"), in-sample, ORB A fixed 20/40
Script: `strategies/playbook_shared/12_playbook_v2_management.py`. v2 day rule: 1 win and done; lock at −$120 or 3 losses.

| Variant | Trades | Win % | $/day | Sum of red days | Worst day | Days ≥ $150 | Max DD |
|---|---|---|---|---|---|---|---|
| Baseline v1 (3 MNQ all in) | 463 | 35.6 | +1.51 | −34,402 | −250 | 14.1% | −2,305 |
| v2 full (probe 1 → add 2 at +10, blended stop, BE at +20, 15-min kill) | 466 | 9.2 | −1.52 | −9,555 | −121 | 4.1% | −2,084 |
| v2 without the blended-stop move | 453 | 21.4 | +1.46 | −16,236 | −208 | 9.0% | −2,210 |
| v2 probe + add only | 466 | 9.4 | −1.44 | −9,649 | −121 | 4.2% | −1,982 |
| **3 MNQ + BE at +20 + 15-min kill (no probe)** | 412 | 30.1 | **+3.21** | −23,211 | −129 | 10.9% | **−1,616** |
| 3 MNQ + BE only | 410 | 28.0 | +2.80 | −24,374 | −129 | 11.5% | −2,044 |
| 3 MNQ + kill only | 398 | 36.7 | +0.25 | −28,571 | −127 | 11.4% | −3,061 |

The blended stop (average entry after the add) sits only ~3.3 pts below the add price, so most added trades are
scratched for a small loss: losses shrink a lot, but so do winners. The playbook's "+3.3 above entry" is a math slip
(it is +6.7 with an add at +10). Breakeven at +20 together with the kill switch is the useful part: max DD −30%,
worst day −$129, and $/day roughly doubles. MFFU 60-day pass odds stay ~0% (too few $150 days to reach $3,000).

## Validation 2025-01-01 → 2026-06-30 (368 RTH days), candidate: 3 MNQ + BE at +20 + 15-min kill
| Variant | Trades | Win % | $/day | Total | Worst day | Max DD |
|---|---|---|---|---|---|---|
| Candidate | 48 | 27.1 | −0.01 | −$3 | −$224 | −$670 |
| Baseline v1 (reference) | 54 | 33.3 | −0.94 | −$347 | −$250 | −$890 |

**Result: break-even on validation; fails the daily-income goal.** Management again reduced drawdown versus v1.
Trade count collapsed (0.13/day vs 0.41 in-sample) because the fixed 65-pt opening-range filter no longer fits the market:

| Year | Median 09:30–09:45 range (pts) | Days with range ≤ 65 |
|---|---|---|
| 2021 | 61 | 55% |
| 2022 | 97 | 14% |
| 2023 | 62 | 58% |
| 2024 | 68 | 47% |
| 2025 | 94 | 21% |
| 2026 H1 | 132 | 4% |

Fixed-point stops, targets and filters do not scale with MNQ's price and volatility (CLAUDE.md asks for ATR units).
Any rescaled version would be a new hypothesis and needs fresh testing; the validation set has now been used for it.

## ORB rebuilt in ATR units (in-sample 2021–2024), script `strategies/playbook_shared/13_orb_atr.py`
Rules fixed before the run. ATR = mean true range of the prior 14 RTH sessions (in-sample median 244.6 pts).
Range filter 0.27 ATR, stop 0.08 ATR, target 0.16 ATR, breakeven at +0.08 ATR, 15-min kill switch;
size = min(3, floor($125 / stop $)); 1 win and done, stop after 2 losses.

| Variant | Trades | Win % | $/day | Days ≥ $150 | Worst day | Max DD |
|---|---|---|---|---|---|---|
| **Candidate** (.27 / .08 / .16) | 491 | 26.7 | **−0.62** | 9.2% | −254 | −2,269 |
| Stop .06 / target .12 | 491 | 26.3 | −2.87 | 7.5% | −244 | −3,296 |
| Stop .10 / target .20 | 493 | 28.6 | −0.29 | 7.9% | −259 | −2,239 |
| Range filter .20 | 189 | 23.8 | −1.71 | 3.1% | −254 | −2,507 |
| Range filter .35 | 756 | 26.2 | −0.91 | 14.1% | −254 | −2,116 |
| No range filter | 1,061 | 25.1 | −4.37 | 19.5% | −254 | −4,641 |
| Reference: fixed points 65/20/40 (same rules) | 455 | 29.2 | +2.61 | 10.8% | −250 | −1,774 |

Candidate by year: 2021 +$19 · 2022 −$1,784 · 2023 +$1,345 · 2024 −$188 (median stop 18–27 pts, 2–3 MNQ).
**Result: no edge.** Every ATR variant is slightly negative; trade count is now steady across years (the scaling works),
but the setup itself does not pay after costs. The fixed-point version's small in-sample profit came from which days
the 65-pt filter happened to pick, and it was already break-even on validation. MFFU 60-day pass odds ~0% in all rows.

## ORB fade v0.9 (in-sample 2021–2024), script `strategies/playbook_shared/15_orb_fade_v09.py`
User rules: 09:30–10:10 range, fade the first 5m close back inside after price trades beyond (until 13:00), limit at 65% of
that bar's body, 1R = 0.1 ATR(14), stop 1.5R, target 4R, +2R → stop +0.5R, $175 risk.
865 trades, 42% wins, −$2.74/day, Sharpe −0.25, max DD −$6,122 (v0.8 breakout: −$2.66/day). Only helpful filter of 7 tried:
require the sweep to reach ≥ 0.03 ATR beyond the edge (+$1.79/day, Sharpe 0.18, 164 trades/yr). Not validated.

## ORB fade v0.10 (adopted 2026-12-15), script `strategies/playbook_shared/16_orb_fade_refine.py` (`V10`)
v0.9 plus: push ≥ 0.06 ATR to arm; stop 0.02 ATR beyond the push extreme (skip if < 0.05 or > 0.30 ATR); target 1.5× stop;
no breakeven; 1 MNQ (skip if > $175). In-sample: 403 trades, 45% wins, +$2.71/day, Sharpe 0.81, max DD −$883, all years positive.
Validation (one run): 139 trades, −$0.75/day, Sharpe −0.16, max DD −$1,640 (v0.9: −$10.60/day). Better, still no proven edge.
The stop change alone (keeping 4R target and BE) was worse than v0.9: Sharpe −0.47, max DD −$9,658.
