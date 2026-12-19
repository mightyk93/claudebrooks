# User ICT · FVG Silver Bullet (MNQ 5m)

**Status:** Rejected (v1 and v2, removed from the cockpit 2026-12-19); negative in-sample (2021–2024) and on validation (2025–2026H1).

Source: the user's saved ICT strategy (cockpit `lists/rules/mine`). Same rules as the cockpit engine (`ictRun`)
and `tradingview/ict_fvg_silver_bullet.pine`.

## Rules (v1)
- Sweep windows 09:30–11:30 and 14:00–15:00 ET, +30 min grace for the MSS/FVG; no setups after 15:30.
- Liquidity: London (02:00–05:00) and pre-market (07:00–09:30) 15m 3-candle swings and session highs/lows, confirmed RTH 15m swings; AM high/low added at 14:00.
- Sweep of a pool → MSS: 5m close beyond the last 3-candle swing, body ≥ 1.5× avg body (20).
- FVG ≥ 4 pts in the MSS leg, overlapping discount (long) / premium (short).
- Limit at the FVG near edge; stop 2 pts beyond the sweep extreme (FVG far edge if > $200); target 2R; BE at 1R;
  exit after 3 closed 5m bars with no new favourable extreme; cancel unfilled after 15 min.
- Size min(3, floor($200 / stop $)). Day: 2 trades, stop after 1 win, 2 losses or −$400. Flat 15:50. News blackout.
- Costs $1.20 RT, 1-tick slip on stops; limit fills need 1 tick through.

## In-sample results (997 days, config hash db9c0b156c)
`python strategies/user_ict_fvg_silver_bullet/backtest.py [in_sample|validation]`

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

## Validation results (370 days, 2025-01 → 2026-06, same config)

| variant | trades | win | $/trade | total | PF | max DD |
|---|---|---|---|---|---|---|
| **Base** | 107 | 36% | −19.0 | −$2,029 | 0.73 | −$2,961 |
| 2-tick slip | 107 | 36% | −19.6 | −$2,102 | 0.72 | −$3,014 |
| Touch fills | 108 | 35% | −21.8 | −$2,354 | 0.69 | −$3,287 |
| London/pre pools only | 79 | 35% | −22.8 | −$1,801 | 0.69 | −$2,019 |
| Entry at FVG midpoint (CE) | 79 | 35% | −10.8 | −$853 | 0.84 | −$2,285 |
| FVG ≥ 6 pts | 103 | 36% | −24.0 | −$2,467 | 0.66 | −$3,566 |
| Displacement 1.2× | 121 | 36% | −16.5 | −$1,999 | 0.75 | −$2,828 |

Base breakdown: exits stop 42 · chop 41 · BE 10 · target 9 · flat 5. AM −$2,854 (78, 33% wins); PM +$825 (29, 45% wins).
By year: 2025 −1,064 · 2026H1 −965. The PM-only gain is 29 trades after a negative PM in-sample: not evidence.

**Verdict:** no edge. Every variant is negative; checkpoint (win ≥ 45%, PF ≥ 1.5, avg > $40) not met on either split. Holdout untouched.

## v2: ICT Silver Bullet NY with user SL management (2026-12-19)
`python strategies/user_ict_fvg_silver_bullet/backtest_v2.py [in_sample|validation]` (config hash 8f5d26bb88). Rules in the script docstring:
windows 09:30–11:30 and 13:05–15:00 (sweep→fill all inside, no grace); limit 8 pts beyond the MSS level (below for longs, above for shorts); stop 2 pts beyond the sweep extreme;
target 2R; no BE, no chop exit; one SL move to 2 pts beyond the first new FVG after a new MSS and a close beyond that FVG (may loosen); time exit 11:30 / 15:00.

| split | variant | trades | win | $/trade | total | PF | max DD |
|---|---|---|---|---|---|---|---|
| in-sample | **Base v2** | 145 | 37% | −24.4 | −$3,541 | 0.70 | −$4,074 |
| in-sample | PM to 15:30 | 166 | 35% | −25.5 | −$4,234 | 0.67 | −$4,535 |
| in-sample | no SL move | 145 | 37% | −26.2 | −$3,803 | 0.69 | −$4,335 |
| in-sample | 2-tick slip | 145 | 37% | −25.3 | −$3,661 | 0.69 | −$4,171 |
| validation | **Base v2** | 71 | 48% | +25.4 | +$1,807 | 1.40 | −$715 |
| validation | PM to 15:30 | 79 | 51% | +32.7 | +$2,583 | 1.54 | −$763 |
| validation | no SL move | 71 | 46% | +29.3 | +$2,083 | 1.44 | −$849 |
| validation | 2-tick slip | 71 | 48% | +24.9 | +$1,767 | 1.38 | −$726 |

In-sample: AM −$3,412 (114, 34% win), PM −$129 (31); every year negative. Validation: AM −$488 (49), PM +$2,295 (22, 68% win).
SL moved in 19 / 8 trades; effect ≈ ±$270 (noise). Touch fills = 1-tick-through results (4 ticks through: validation +$1,523).

**Verdict:** checkpoint (win ≥ 45%, PF ≥ 1.5, avg > $40) not met on either split. Validation is positive but in-sample is negative in all four years,
so the validation gain is not evidence of edge (mostly 22 PM trades). Holdout untouched. Decision on the rulebook is the user's.

### v2 AM only (user removed the PM window, 2026-12-19)
`report_v2.py` → `reports/ict_sb_v2_am_*` and the cockpit Backtest tab. Pipeline metrics, project sizing (min $150 or floor÷12, max 3 MNQ).

| split | limits placed | trades | win | exp R net | PF | $ total | max DD |
|---|---|---|---|---|---|---|---|
| in-sample | — | 114 | 34% | −0.15 | 0.72 | −$943 | −$1,120 |
| validation | 126 | 49 | 39% | −0.10 | 0.83 | −$329 | −$564 |

Validation gate: **fail** on all six checks (49 < 75 trades, exp R ≤ 0 on both splits, MC no better than the random baseline).

### v2 AM variants (2026-12-19)
| variant | split | trades | win | exp R net | PF | $ total |
|---|---|---|---|---|---|---|
| A: max 4/day, no stop after a win | in-sample | 114 | 34% | −0.15 | 0.72 | −$943 |
| A | validation | 49 | 39% | −0.10 | 0.83 | −$329 |
| B: shorts 1R target | in-sample | 103 | 35% | −0.16 | 0.70 | −$513 |
| B | validation | 45 | 42% | −0.05 | 0.91 | −$383 |

A is identical to the base: no day ever produced another setup after a win or a 2nd trade within the cap. B: gate fail on all checks.
