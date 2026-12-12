# Playbook — VWAP + 21 EMA trend pullback (user's MFFU playbook)

**Status:** research only, in-sample. Clearly negative.

**Definition tested:** entries 10:00–14:00 ET. Bias = last closed 15m close above session VWAP and 15m EMA21 rising
(mirror for shorts). 5m bar dips into the [EMA21_5m, VWAP] zone (low ≥ zone bottom − 5) and closes above the zone top
as a bull candle → enter next open. Stop = max(15, beyond the candle), skip if > 20 ("fixed" = 15). Target 25 or 30.
Fixed 3 MNQ, same day rules and costs as the ORB.

| Variant | Trades | Skipped | Win % | $/trade | $/day | Green days | Max DD | MFFU pass / fail |
|---|---|---|---|---|---|---|---|---|
| 15/25 | 1,115 | 1,007 | 34.8 | −14.9 | −16.7 | 38.7% | −17,207 | 0% / 29% |
| 15/25 fixed | 1,458 | 0 | 34.0 | −13.0 | −19.1 | 49.7% | −19,463 | 0% / 41% |
| 15/30 | 1,130 | 1,012 | 31.0 | −15.3 | −17.4 | 34.8% | −17,494 | 0% / 35% |
| 15/30 fixed | 1,479 | 0 | 30.4 | −12.8 | −19.0 | 44.9% | −19,208 | 0% / 47% |
| **Playbook combined** (ORB A 20/40 + VWAP 15/30) | 1,158 | 1,322 | 31.5 | −13.4 | −15.6 | 36.1% | −15,804 | 0% / 35% |

Break-even win rate at 15/30 is ≈ 36% after costs; the setup wins ~31%.
Script: `strategies/playbook_shared/11_playbook_backtest.py`.
