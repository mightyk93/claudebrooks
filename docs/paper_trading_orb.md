# Paper trading the ORB fade (rules v0.11, `orb_atr` in `rules/params.yaml`)

**Purpose:** a forward test on live data with no real money. Backtest (`16_orb_fade_refine.py`, V10, 1 MNQ):
in-sample 2021–24 465 trades (≈115/yr), 38% wins, −$0.77/day, Sharpe −0.20, max DD −$2,211; validation 2025–mid-2026 171 trades, −$4.20/day, Sharpe −0.82, max DD −$2,381.
No edge: v0.10 (10:10 range) tested better (+$2.71/day in-sample). The paper test is the evidence.
The tool never places orders; **you** place every order on a sim account.

## Rules (summary; full text in `rules/rulebook.md` §3b)
- ATR = mean true range of the prior 14 RTH sessions. Range = high/low of 09:30–10:00 ET (no width skip).
- Setup: from the 10:00 bar, a 5m bar trades **at least 0.06 × ATR** beyond the range high or low (a sweep; that side arms).
  The first 5m bar that then **closes back inside** (same bar counts) is the reclaim bar. Fade it (swept above → SHORT,
  swept below → LONG). Reclaim bars must close by 13:00. Sweeps on both sides before the reclaim → ambiguous, skip.
- Sweep extreme = highest high (short) / lowest low (long) from the first sweep bar through the reclaim bar.
- Entry: limit at 65% of the reclaim bar's body, from its close toward the broken edge. Cancel after 15 min or if price reaches the target first.
- Stop = sweep extreme + 0.02 × ATR beyond it, distance rounded out to the tick. Skip the setup if the stop is closer
  than 0.05 × ATR or wider than 0.30 × ATR from the limit. Target = 1.5 × the stop distance. No breakeven move, no other exit.
- Size = 1 MNQ; size 0 (stop > $175, i.e. > 87.5 pts) → no trade. A skipped setup does not end the day: keep watching for a new sweep.
- One order/position at a time. One win and done; stop after 2 losses or −$240; flat by 15:50 ET (FOMC 13:58, no entries after 13:30).

## Daily routine (ET)
1. **Before 10:00:** export the last ~25 sessions of 5m bars (or 1m) from TradingView/Tradovate to CSV (columns `time,open,high,low,close`; naive times are read as New York time, unix seconds as UTC).
2. **At 10:11, then after each 5m bar until 13:00:** re-export and run
   `python -m brooks.paper plan --bars bars.csv` (add `--fomc` on FOMC days; `--atr 240` to override if you have no history).
   Bars still forming are ignored. It prints range, ATR, the sweep levels that arm each side and the allowed stop range in points;
   once a reclaim bar has closed: side, sweep extreme, limit, stop, target (pts and $), $ for 1 MNQ, size (or the skip reason:
   stop too close / too wide / "size 0") and a 5m estimate of the order status.
3. **After you enter:** `python -m brooks.paper manage --bars bars.csv --side short --fill 20500.25 --stop 20512.50 --entry-time "2026-12-14 10:26"`
   (stop = SL from the plan; add `--target` to use the plan's TP, otherwise 1.5 × stop distance from your fill)
   tells you whether the stop or target was touched. There is no breakeven move: leave the bracket alone.
4. **Log every day, including no-trade days:**
   `python -m brooks.paper log --date 2026-12-14 --side short --atr 200 --range-pts 52 --signal-close 10:25 --qty 1 --limit 20500.25 --stop 20512.50 --entry 20500.25 --exit 20481.75 --reason TP --followed Y`
   or `... log --date 2026-12-14 --no-trade no_reclaim` (or `stop_too_wide`, `size0`, ...). The journal is `journal/paper_orb.csv`.
5. `python -m brooks.paper summary` any time.

Check the calendar yourself for FOMC/CPI/NFP (no positions or orders T−2..T+2 min); the tool does not know the news calendar.
TradingView: `tradingview/orb_atr.pine` ("ORB fade v0.11") draws the range, the sweep extreme, the reclaim bar and LMT/SL/TP lines
(price, $ and R) and fires alerts (no orders).

## Pre-registered checkpoints (proposal; edit before you start, not after)
- First checkpoint after **60 trades** (≈ 7 months at ~0.4 trades/day). Continue only if average $/trade > 0,
  max drawdown better than −$1,500 and rule violations ≤ 10%. Otherwise stop and review.
- Compare with the backtest in each summary. Limit fills (queue position) and your own execution are what the backtest cannot show.
- Record deviations honestly (`--followed N`); a violated trade is not evidence about the rules.

## Limits
- It needs a bar export each time: no live feed is wired in. A Databento Live feed could automate this later (needs a key and a decision).
- Confirm MFFU limits and news rules in their help centre before any live use; this is a simulation only.
