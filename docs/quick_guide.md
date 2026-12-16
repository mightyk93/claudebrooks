# ORB Cockpit · Quick Guide

From an idea to a tested strategy in 8 steps. Everything in the cockpit is simulated: no real money moves.
Cockpit: https://claude.ai/artifact/XBH8uS2KkwEhUduE8YotQN (also the **Quick Guide** tab inside it).

1. **Write your strategy.** Open **Rules** and press the green **New** button. Give it a title and fill in the six steps: Range, Signal, Entry, Exits, Day limits, Checkpoint. Press **Save**.
   *Tip: take a screenshot of a strategy you like and ask Claude to write the six steps for you.*
2. **Validate it.** Open **Strategies**, find your strategy and press **Validate**. All ✓ means it fits the account rules.
   A ✗ means fix it under Rules → Edit, save, then validate again (once per saved version).
3. **Copy the Pine Script.** Under Strategies, press **Copy Pine Script** ("copied" appears).
   To change it first, press **Edit & save Pine Script**, edit or paste your own, then save.
4. **Add it to the terminal.** Open **Commands**, scroll to **Import a TradingView indicator**, paste the script and press **Add to terminal**.
   Already have an indicator in TradingView? Export it as a .pine file and drop it in the same box.
5. **Pick what to test.** Open **Terminal** and tick the indicators you want. Tick **Pause on … signal** to stop the replay at every signal.
6. **Replay a random day.** Press **Random replay**, then **Play**. It plays a real past MNQ day (1-minute bars, Jan 2021 to Jun 2026; later dates stay locked for the final test). 0.5x, 1x and 5x set the speed; 1m, 5m and 15m under MNQ change the timeframe.
7. **Trade it.** Pick 1–3 contracts and press **Buy market** or **Sell market**. The stop and target show in $ and R. On an ORB setup, press **Place ORB limit order** (it cancels itself after 15 min). Use **Flatten** if needed (**Stop to breakeven** is a manual tool, not an ORB rule). The ATR gauge shows how much of the day's ATR(14) range is used (0 to 1). The experimental **midday box** works the same way with **Place midday market order**.
8. **Repeat 6–7 until you make +$3,000**, the MFFU Pro 50K profit target. Every sim trade is logged in **Journal** with your drawings.

**Pass or fail:** if your balance drops through the $2,000 trailing drawdown, the evaluation fails: the strategy is not good enough yet. Change it under Rules and start again.

**Save your work:** **ORB package** (top of the page) saves everything in one .zip: strategies (.md and Pine), logs, a chart screenshot. **Import ORB** loads a package on another device and only adds what is missing.

**From sim to real money**
1. Claude backtests the strategy on past data (in-sample, then validation; every result is on the Strategies tab).
2. It passes the sim replay above.
3. Paper trade it for 60 days.
4. Only then trade real money, small size, aiming for about $50–100 a day.

You place every order. Check MFFU's help centre for the current rules before going live.
