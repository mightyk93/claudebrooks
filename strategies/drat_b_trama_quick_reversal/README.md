# B — TRAMA quick reversal (Drat / TRAMA material)

**Status:** research only. **Failed validation** with the 200 TRAMA trend filter.

**Definition tested** (PDF "Quick Reversal Wins", p.15): price below TRAMA20 ≥ 6 bars then closes above; TRAMA50 10–60 pts away; enter next open; TP = TRAMA50; stop = 12-bar low − 2 ticks; 12-bar time exit. B2 = enter on the second breakout of TRAMA20. Shorts mirrored. Filter: close > TRAMA200 (longs).

| Run | Trades | Win % | $/trade | $/day | Max DD |
|---|---|---|---|---|---|
| B, in-sample 5m, fixed 10 MNQ | 936 | 60.9 | −25 | −23 | −42,130 |
| B + TRAMA200, in-sample 5m, 10 MNQ | 130 | 70.8 | +48 | +6 | −3,666 |
| B + TRAMA200, **validation**, 10 MNQ | 51 | 64.7 | −156 | −21 | −12,406 |
| B + TRAMA200, validation, 10 MNQ if stop ≤ 15 pts else 2 MNQ | 51 | 64.7 | −34 | −4.6 | −2,639 (> MFFU $2,000 limit) |

Only 1 of 130 in-sample trades had a stop ≤ 15 pts on 5m. Code: `strategies/drat_trama_shared/` (08, 09, 10).
