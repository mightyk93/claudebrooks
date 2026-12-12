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
