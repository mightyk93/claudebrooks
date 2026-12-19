# backtest.md — MNQ Strategy Simulation & Validation Spec (rules v0.13)

Every number here is a threshold in `rules/params.yaml` (mirrored in `rules/rulebook.md`). Change them only through the CLAUDE.md rule-change workflow.
Code: `src/brooks/backtest/` (simulator, metrics, pipeline, report), `src/brooks/risk/` (sizing, MFFU), `src/brooks/freeze.py`.

## 1. Objective & scope
- **Goal:** find an intraday MNQ strategy that survives costs, a validation gate and one holdout run, then pass the MFFU Pro 50K evaluation.
- **Strategies:** none active (v0.13 clean slate). `random_baseline` is a test strategy that proves the pipeline and sets the no-edge baseline; it is never a candidate. Removed strategies are listed in the cockpit **History** tab.
- **Data:** Databento MNQ 1-minute OHLCV, continuous contract (prior-day volume roll, back-adjusted), resampled to 5-minute (signals) and 15-minute (context). 1-minute bars are kept for intrabar resolution.

| Split | Dates (trading date, 18:00 ET roll) | Use |
|---|---|---|
| In-sample | 2021-01-01 → 2024-12-31 | Build and refine |
| Validation | 2025-01-01 → 2026-06-30 | Validation gate |
| Holdout | 2026-07-01 → last date in `data/holdout` | One run, automatic after the user freezes the rules |

## 2. Execution model (closed bars only)
| Item | Rule |
|---|---|
| Signal | Uses only bars that have closed; every strategy passes `tests/test_lookahead.py` |
| Entry | Stop order 1 tick beyond the signal bar, working from bar t+1; cancelled after 2 bars |
| Gap fill | Worse of the stop price and the bar open, plus slippage (1 tick base, 2 ticks stress) |
| Stop | 1 tick beyond the other end of the signal bar; skip if > 1.5 × ATR(14) |
| Same-bar stop/target | The bar's 1-minute bars are replayed in order (also for the entry bar). Stop and target in the same 1m bar, or no 1m data: **stop first** |
| Targets | Need a trade through the price |
| Exit A — fixed | All at 3R |
| Exit B — scale | Half at 1R; stop to fill + round-turn cost (commission + 1 tick slippage, rounded up to the tick = 1.00 pt); rest at 3R or measured move |
| Rule exit | `orders.exit_mode` (default fixed); reports always show both |
| Time stop | 15:45 ET; flat by 15:55 ET (our buffer before MFFU's 16:10 auto-close); half-days: same gap before the early close |
| News | No position or order T−2 → T+2 min around FOMC, FOMC minutes, NFP, CPI; skip the 09:30 bar on CPI/NFP days |

## 3. Costs & sizing
- **Costs:** $1.20 round-turn commission; 1 tick slippage per side on stop orders; stress test at 2 ticks.
- **Normal sizing** (all strategies, evaluation and funded): all-in loss per contract = (stop + 0.5 pt) × $2 + $1.20. Budget = min($150, distance to floor ÷ 12), halved after 3 straight losses. Contracts = floor(budget ÷ all-in loss), **1–3 MNQ**, skip if 0. Twelve straight losses never breach the $2,000 floor.
- **Recovery martingale** (evaluation backtest only): next size = smallest n whose win at target repays the open deficit plus one 1-contract win; max 30 MNQ; never a size whose stop-out leaves < $50 above the floor; no halving, no $150 cap. Ladder with costs at a 20-pt stop: 1, 2, 3, 4, 5, 7, 9, 13, 17, 23, 30.

## 4. Filters
- Signal bar closes in (09:30, 11:30] ET.
- Max 2 trades and 2 losses per day.
- No trade in "unclear" context (regime rule in rulebook §1).
- News blackout as §2.

## 5. Outputs (every run: `reports/<kind>_<UTC time>_v<rules>_<config hash>.json` + `.html`)
- **Header:** rule version, config hash, split(s), dates, exit mode, run time.
- **Per strategy, both exit variants × base / 2-tick stress / without top 2 trades:** trades, win rate, gross and net R per trade, profit factor, Sharpe per trade, daily Sharpe (net R per day incl. no-trade days, × √252), max drawdown in R and in $ (normal sizing on a running Pro 50K account), max losing streak, average win and loss in R, **time in trade** (average and median minutes, entry fill to exit), exits by reason, trades decided by the 1m replay.
- **Slices:** by regime, HTF bias (with / against / flat), side, exit reason.
- **Monthly summary:** trades, win rate, net R, expectancy, $ at normal sizing, average hold.
- **Charts (HTML report and cockpit Backtest tab):** monthly net R bars, equity curve with linear regression (slope, R²), drawdown, R distribution with a normal (bell) curve, R vs time in trade with regression, time-in-trade histogram, expectancy by slice, Monte Carlo outcome bars, days-to-pass histogram.
- **MFFU Pro 50K Monte Carlo:** 10,000 paths; block bootstrap of 5 consecutive real trading days (no-trade days included); EOD trailing $2,000 floor without the post-payout lock; intraday breach via MAE; $3,000 target; 2 min days; 50% consistency; stop for the day at +$1,450; 60-trading-day timeout. Reports pass / fail / timeout %, median days to pass and to fail, for normal sizing and the recovery martingale, beside the random baseline.

## 6. Go / no-go
### Validation gate — `python -m brooks.run validate`
| Check | Threshold |
|---|---|
| Validation trades | ≥ 75 |
| Validation net expectancy | > 0R |
| In-sample net expectancy | > 0R |
| Net expectancy at 2-tick slippage | ≥ −0.05R |
| MC pass rate at `mc_size` (normal or a user-chosen fixed N MNQ) | ≥ random baseline at the same sizing + 5 points; waivable only on user approval (`mc_check_waived`) |

The random baseline itself scored +0.17R on validation (100 trades) but −0.01R in-sample and ~0% MC pass: the in-sample and Monte Carlo checks are what stop luck from passing.

### Freeze — user-triggered only
`python -m brooks.freeze` (or the user says "freeze"). Refused unless the gate passed for exactly the current rules (config hash). Sets `frozen: true`, tags the rulebook FROZEN, writes a CHANGELOG entry.

### Holdout — automatic, once
Runs right after the freeze on 2026-07-01 → last date available, prints the monthly summary and writes `reports/holdout_status.json`. One run per rule hash.

| Holdout gate | Threshold |
|---|---|
| Trades (by target R) | ≥ 5 if > 2R · ≥ 12 if 1–2R · ≥ 20 if ≤ 1R |
| Median net R per trade, without the best 2 and worst 2 | > 0R |
| Share of trades that hit the full target (v0.13.12) | ≥ 1 ÷ (1 + target R), e.g. 25% at 3R |
| Max drawdown at normal sizing | < $2,000 |

(v0.13.11. The MC pass rate is still reported but is no longer a holdout check.)

**Pass → start the MFFU Pro 50K evaluation** at normal sizing (max 3 MNQ). A human places every order.

## Known limits
- The validation set was used to reject many earlier strategies; a validation pass is weak evidence. The holdout (≈ 5.5 months) and the evaluation itself are the real tests.
- No sizing scheme creates an edge: with no edge the chance of +$3,000 before −$2,000 is at most ~40%, lower with a trailing floor and costs. Compare every result to the baseline.
- MFFU shows no evaluation time limit; the 60-day timeout stands for the monthly fees.
- At current volatility the $150 all-in budget skips 1-contract trades with stops wider than ~73 pts.
