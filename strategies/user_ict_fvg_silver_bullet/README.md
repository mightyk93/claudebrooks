# User ICT · FVG Silver Bullet (MNQ 5m)

**Status:** Research; negative in-sample (2021–2024). Not taken to validation.

Source: the user's saved ICT strategy (cockpit `lists/rules/mine`). Same rules as the cockpit engine (`ictRun`)
and `tradingview/ict_fvg_silver_bullet.pine`.

## Rules (v1)
- Windows 10:00–11:00 and 14:00–15:00 ET, +30 min grace for the MSS; no setups after 15:30.
- Liquidity: PDH/PDL, London and pre-market highs/lows, 3-candle 15m swings (prior day included); AM high/low added at 14:00.
- Sweep of a pool → MSS: 5m close beyond the last 3-candle swing, body ≥ 1.5× avg body (20).
- FVG ≥ 4 pts in the MSS leg, overlapping discount (long) / premium (short).
- Limit at the FVG near edge; stop 2 pts beyond the sweep extreme (FVG far edge if > $200); target 2R; BE at 1R;
  exit if not at +0.5R after 3 bars; cancel unfilled after 15 min.
- Size min(3, floor($200 / stop $)). Day: 2 trades, stop after 1 win, 2 losses or −$400. Flat 15:50. News blackout.
- Costs $1.20 RT, 1-tick slip on stops; limit fills need 1 tick through.

## In-sample results (997 days, config hash db9c0b156c)
`python strategies/user_ict_fvg_silver_bullet/backtest.py`

| variant | trades | win | $/trade | total | PF | max DD |
|---|---|---|---|---|---|---|
| **Base** | 313 | 38% | −12.8 | −$4,000 | 0.78 | −$4,212 |
| 2-tick slip | 313 | 38% | −13.6 | −$4,260 | 0.77 | — |
| Touch fills | — | — | — | −$3,932 | 0.79 | — |
| London/pre pools only | 240 | — | — | −$2,952 | 0.79 | — |
| Entry at FVG midpoint (CE) | 230 | — | — | −$1,662 | 0.88 | — |
| FVG ≥ 6 pts | 277 | — | — | −$2,077 | 0.86 | — |
| Displacement 1.2× | 356 | — | — | −$5,710 | 0.75 | — |
| Chop exit off (diag.) | 308 | 28% | — | −$4,576 | 0.80 | — |
| Chop off + CE (diag.) | 228 | — | — | −$1,004 | 0.94 | — |

Base breakdown: exits stop 83 · chop 173 · BE 23 · target 23 · flat 11. AM −$2,060 (236), PM −$1,940 (77).
By year: 2021 −2,593 · 2022 +974 · 2023 −1,629 · 2024 −752.

**Verdict:** no edge. Every variant is negative; checkpoint (win ≥ 45%, PF ≥ 1.5, avg > $40) not met.
