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
