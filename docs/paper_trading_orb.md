# Paper trading the ORB fade (rules v0.9, `orb_atr` in `rules/params.yaml`)

**Purpose:** a forward test on live data with no real money. Backtest (in-sample 2021–24): 865 trades (≈0.86/day),
42% wins, −$2.74/day, max DD −$6,122: no edge shown. A positive paper result would be new evidence; a negative one ends the idea.
The tool never places orders; **you** place every order on a sim account.

## Rules (summary; full text in `rules/rulebook.md` §3b)
- ATR = mean true range of the prior 14 RTH sessions. **1R = 0.1 ATR.** Range = high/low of 09:30–10:10 ET (no width skip).
- Setup: from the 10:10 bar, a 5m bar trades beyond the range; the first 5m bar that **closes back inside** (same bar counts)
  is the reclaim bar. Fade it (broke above → SHORT, broke below → LONG). Reclaim bars must close by 13:00.
- Entry: limit at 65% of the reclaim bar's body, from its close toward the broken edge. Cancel after 15 min or if price reaches the target first.
- Stop 1.5R, target 4R; at +2R move the stop to +0.5R. No other exit. One order/position at a time.
- Size min(3, floor($175 / stop $)); size 0 → no trade. One win and done; stop after 2 losses or −$240; flat by 15:50 ET (FOMC 13:58, no entries after 13:30).

## Daily routine (ET)
1. **Before 10:10:** export the last ~25 sessions of 5m bars (or 1m) from TradingView/Tradovate to CSV (columns `time,open,high,low,close`; naive times are read as New York time, unix seconds as UTC).
2. **At 10:11, then after each 5m bar until 13:00:** re-export and run
   `python -m brooks.paper plan --bars bars.csv` (add `--fomc` on FOMC days; `--atr 240` to override if you have no history).
   Bars still forming are ignored. It prints range, ATR, 1R in points and, once a reclaim bar has closed: side, limit,
   stop, target, BE trigger and new stop with $ and R, contracts (or "size 0"), and a 5m estimate of the order status.
3. **After you enter:** `python -m brooks.paper manage --bars bars.csv --side short --fill 20500.25 --entry-time "2026-12-14 10:26"`
   tells you when the +2R → +0.5R stop move applies and when the stop/target level was touched.
4. **Log every day, including no-trade days:**
   `python -m brooks.paper log --date 2026-12-14 --side short --atr 200 --range-pts 52 --signal-close 10:25 --qty 3 --limit 20500.25 --entry 20500.25 --exit 20420.25 --reason TP --followed Y`
   or `... log --date 2026-12-14 --no-trade no_reclaim`. The journal is `journal/paper_orb.csv`.
5. `python -m brooks.paper summary` any time.

Check the calendar yourself for FOMC/CPI/NFP (no positions or orders T−2..T+2 min); the tool does not know the news calendar.
TradingView: `tradingview/orb_atr.pine` draws the range, reclaim bar and LMT/SL/TP/BE lines and fires alerts (no orders).

## Pre-registered checkpoints (proposal; edit before you start, not after)
- First checkpoint after **60 trades** (≈ 3 months at ~0.86 trades/day). Continue only if average $/trade > 0,
  max drawdown better than −$1,500 and rule violations ≤ 10%. Otherwise stop and review.
- Compare with the backtest in each summary. Limit fills (queue position) and your own execution are what the backtest cannot show.
- Record deviations honestly (`--followed N`); a violated trade is not evidence about the rules.

## Limits
- It needs a bar export each time: no live feed is wired in. A Databento Live feed could automate this later (needs a key and a decision).
- Confirm MFFU limits and news rules in their help centre before any live use; this is a simulation only.
