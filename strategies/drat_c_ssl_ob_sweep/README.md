# C — SSL sweep + order block + TRAMA20 (Drat / SMC material)

**Status:** research only. Negative in-sample (not run on validation).

**Definitions** (agreed with user; the PDF only points to LuxAlgo indicators): SSL = swing lows (3-bar fractal, 24 h) + prior-day low + overnight low; sweep = trades below, closes back above; bullish OB = last down candle before a strong break of the last swing high (zone invalid on close below); C1 = sweep then close above TRAMA20 within 6 bars; C2 = C1 with the sweep low inside an OB. Stop sweep low − 2 ticks; target TRAMA50 else nearest BSL; 2 h time exit.

| Variant (5m, 10 MNQ) | Trades/day | Win % | $/trade | $/day |
|---|---|---|---|---|
| C1 sweep only | 0.98 | 53 | −53 | −52 |
| C2 sweep + OB | 0.30 | 58 | −29 | −9 |
| C2 LuxAlgo-style OB, 10 MNQ ≤ 15 pts else 2 | 0.34 | 58 | −20 | −7 |

Code: `strategies/drat_trama_shared/09_trama_filter_ob_liquidity.py`, `10_b200_validation.py`.
