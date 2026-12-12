# A — Heikin-Ashi doji reversal (Drat / TRAMA material)

**Status:** research only, no rules adopted. Negative after costs.

**Definition tested** (PDF "The Setup", pp. 10–12): ≥3 of the last 4 Heikin-Ashi candles against, then an HA doji (body ≤ 15% of range); stop-entry 1 tick beyond the doji's HA high (valid next bar only); stop 2 ticks beyond its HA low; target nearest TRAMA 20/50/200. Shorts mirrored.

| Variant | TF | Trades/day | Win % | Avg R | $/day (1 MNQ-risk $125) |
|---|---|---|---|---|---|
| A | 1m | 1.99 | 53.7 | −0.17 | −35 |
| A | 5m | 1.77 | 52.5 | −0.16 | −29 |
| A′ (target ≥ 1R) | 1m / 5m | 2.0 / 1.6 | 31 / 32 | −0.23 / −0.15 | −49 / −23 |

In-sample only. Code: `strategies/drat_trama_shared/08_trama_feasibility.py` (`setup_a`, `setup_a_minrr`).
