# MNQ Cockpit · Quick Guide

Rules v0.13 is a clean slate: no strategy is active. Everything in the cockpit is simulated: no real money moves.
Cockpit: https://claude.ai/artifact/XBH8uS2KkwEhUduE8YotQN (also the **Quick Guide** tab inside it).

1. **Write your strategy.** Open **Rules** and press **New**. Fill in the six steps: Range, Signal, Entry, Exits, Day limits, Checkpoint. Press **Save**.
   *Tip: take a screenshot of a strategy you like and ask Claude to write the six steps for you.*
2. **Check it.** Open **Strategies** and press **Validate**. All ✓ means it fits the account rules; a ✗ means edit, save and validate again.
3. **Copy the Pine Script.** Under Strategies, press **Copy Pine Script** (or **Edit & save Pine Script** first).
4. **Add it to the terminal.** Open **Commands** → **Import a TradingView indicator**, paste the script and press **Add to terminal**.
5. **Replay a random day.** In **Terminal**, tick your indicator (and **Pause on … signal**), press **Random replay**, then **Play**. Real MNQ 1-minute bars, Jan 2021 to Jun 2026; later dates stay locked for the holdout. 1m, 5m, 15m and 1h (chart toolbar) change the timeframe; the purple line is the 15m SMA(14) of open+close on every timeframe.
6. **Trade it.** Pick 1–3 contracts, **Buy market** / **Sell market**, **Flatten** if needed. Every sim trade is logged in **Journal**.
7. **Repeat until +$3,000** (MFFU Pro 50K target). Dropping through the $2,000 trailing drawdown is a fail: change the strategy and start again.

**Tabs:** **Backtest** shows the latest validation report (charts, Monte Carlo, gate). **History** lists the removed strategies and the tools that are active.

**Save your work:** **Package** saves everything in one .zip; **Import** loads it on another device and only adds what is missing.

**From sim to real money**
1. Ask Claude to backtest the strategy: `python -m brooks.run validate` (in-sample + validation, gate: ≥ 75 trades, see `docs/backtest.md`).
2. Gate passed → you freeze the rules (`python -m brooks.freeze`); the holdout runs once, automatically, with a monthly summary.
3. Holdout passed → start the MFFU Pro 50K evaluation (max 3 MNQ normal sizing).
4. Only then trade real money, small size.

You place every order. Check MFFU's help centre for the current rules before going live.
