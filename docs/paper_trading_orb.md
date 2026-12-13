# Paper trading the ORB (rules v0.6, `orb_atr` in `rules/params.yaml`)

**Purpose:** a forward test on live data with no real money. Backtest: in-sample ATR version −$0.62/day (no edge), the
fixed-point version break-even on validation. A positive paper result would be new evidence; a negative one ends the idea.
The tool never places orders; **you** place every order on a sim account.

## Rules (summary; full text in `rules/rulebook.md` §3b)
- ATR = mean true range of the prior 14 RTH sessions. Range = 09:30–09:45 ET high/low; skip day if range > 0.27 ATR.
- Signal = first 5m close beyond the range (bars closing 09:50–11:00; skip 10:00/10:05 closes on ISM days). Enter market at the next bar open.
- Stop 0.08 ATR, target 0.16 ATR (typically ~19 / ~38 pts), move stop to entry + 1 tick at +0.08 ATR,
  exit at the close of the 3rd 5m bar with no new favourable extreme. Flat by 15:50 ET (FOMC days 13:58, no entries after 13:30).
- Size min(3, floor($150 / stop $) (v0.7)). One win and done; stop after 2 losses or −$240.

## Daily routine (ET)
1. **Before 09:45:** export the last ~25 sessions of 5m bars (or 1m) from TradingView/Tradovate to CSV (columns `time,open,high,low,close`; naive times are read as New York time, unix seconds as UTC).
2. **At 09:46, then after each 5m bar until 11:00:** re-export and run
   `python -m brooks.paper plan --bars bars.csv` (add `--fomc` on FOMC days; `--atr 240` to override if you have no history).
   Bars still forming are ignored. It prints range, limit, SKIP / WAITING / SIGNAL with stop, target, BE and size.
3. **After you enter:** `python -m brooks.paper manage --bars bars.csv --side long --fill 20500.25 --entry-time "2026-12-14 09:56"`
   tells you when BE applies, when the kill switch fires, and when stop/target level was touched.
4. **Log every day, including no-trade days:**
   `python -m brooks.paper log --date 2026-12-14 --side long --atr 240 --range-pts 52 --signal-close 09:55 --qty 3 --entry 20500.25 --exit 20538.75 --reason TP --followed Y`
   or `... log --date 2026-12-14 --no-trade wide_range`. The journal is `journal/paper_orb.csv`.
5. `python -m brooks.paper summary` any time.

Check the calendar yourself for 10:00 releases beyond ISM (JOLTS, consumer sentiment) and any FOMC/CPI/NFP risk; the tool only knows the ISM-day approximation.

## Pre-registered checkpoints (proposal; edit before you start, not after)
- First checkpoint after **60 trades** (≈ 5–6 months at ~0.45 trades/day). Continue only if average $/trade > 0,
  max drawdown better than −$1,500 and rule violations ≤ 10%. Otherwise stop and review.
- Compare with the backtest in each summary. Slippage on market orders and your own fills are what the backtest cannot show.
- Record deviations honestly (`--followed N`); a violated trade is not evidence about the rules.

## Limits
- It needs a bar export each time: no live feed is wired in. A Databento Live feed could automate this later (needs a key and a decision).
- Confirm MFFU limits and news rules in their help centre before any live use; this is a simulation only.
