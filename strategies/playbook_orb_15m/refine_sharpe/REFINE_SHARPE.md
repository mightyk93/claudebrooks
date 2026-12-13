# ORB 15m — Sharpe refinement (docs/mnq_sharpe_guideline.md)

Research only. No rule, params or rulebook change. Holdout untouched. Validation **not** run (gate failed for both studies).

**Reproduce:** `python strategies/playbook_orb_15m/refine_sharpe/refine_sharpe.py orb_atr` (and then `orb_fixed`). Each takes ~3 min.
Results are in `refine_sharpe_results.json` (both studies; aggregates only) and in `refine_sharpe_results_<study>.json`.

## Method
- The trade logic is the original code (`playbook_shared/11` signals, `12` manage). The baselines reproduce
  `strategies/_cross_strategy/metrics` exactly: orb_atr has 491 trades and Sharpe −0.386; orb_fixed has 412 trades and Sharpe 0.53.
- Metrics: daily net $ over the 1,031-day uniform RTH universe (zero days included), with Rf = 0 and P&L in $.
  Sortino uses the downside RMS of daily P&L. Calmar = mean daily × 252 / |max DD of the daily equity curve|.
  Stress doubles the slippage (TICK 0.25 → 0.50 on entry, stop and kill fills).
- Two separate pre-registered grids, **48 configs each** (2 × 2 × 3 × 2 × 2):
  - entry window ends 11:00 or 10:30. The 09:30–09:35 skip is already built in, because the first entry comes after 09:50.
  - FOMC/CPI/NFP-day filter off or on.
  - prior-day ATR percentile over the trailing 250 sessions: none, skip above 80, or skip below 20.
  - trend filter off or on: prior close vs a daily EMA20, with the trend taken only.
  - stop/target: orb_atr .08/.16 or .10/.20 ATR; orb_fixed 20/40 or 25/50 pts.
- Selection: the best 2021–22 Sharpe among configs with ≥ 100 trades in each fit year. That config is then tested on
  2023 and 2024 with no re-tuning. A rolling refit (2022–23 → 2024) was also run.
  Validation gate: the mean test Sharpe must be ≥ 1.0.

## Results (in-sample 2021–2024)
| | orb_atr ($175) | orb_fixed |
|---|---|---|
| Baseline Sharpe / Sortino / Calmar / PF | −0.39 / −0.58 / −0.15 / 0.92 | 0.53 / 0.94 / 0.48 / 1.14 |
| Baseline trades/yr · win · $/trade | 120 · 26.7% · −$5.3 | 101 (2022: 29) · 30.1% · +$7.8 |
| Baseline 2-tick stress Sharpe | −0.67 | 0.33 |
| Configs meeting the ≥ 100/yr floor (fit 21–22) | 2 / 48 | **0 / 48** (2022 has only 29 trades even in the baseline) |
| WF pick | 11:00, no filters, stop .10 / tgt .20 | none meets the floor. Best ignoring it: news on, skip ATR pct < 20 (51 trades/yr) |
| Fit 21–22 Sharpe → test 2023 / 2024 | −0.52 → −0.16 / +0.42 (mean 0.13) | 0.99 → −0.26 / +0.42 (mean 0.08) |
| Rolling fit 22–23 → 2024 | news-on pick → −0.01 | no eligible config |
| Pick, full IS Sharpe / 2-tick | −0.17 / −0.29 | 0.54 / 0.41 |
| ±10% nudges (full IS Sharpe range) | −0.48 … −0.09 (no collapse, but all negative) | 0.25 … 0.70 (stop ±10% roughly halves it) |
| Long / short Sharpe | −0.35 / +0.11 | 0.43 / 0.33 |
| Best full-IS Sharpe in the grid (hindsight) | 0.01 | 0.64 (35 trades/yr) |
| Validation | not run | not run |

## Guideline checklist
| Item | orb_atr | orb_fixed |
|---|---|---|
| Sharpe ≥ 1.0 (backtest) | FAIL (−0.17) | FAIL (0.54) |
| Sortino > 2, Calmar > 2, PF > 1.5 | FAIL | FAIL |
| Doubled slippage stays ≥ 1.0 Sharpe | FAIL | FAIL |
| ≥ 100 trades/yr in every year | pass (101–146) | FAIL (2022: 21–29) |
| Walk-forward holds across windows | FAIL (test mean 0.13) | FAIL (0.08; 2023 negative) |
| Parameter stability ±10% | smooth, but around a negative level | partial: stop nudges halve Sharpe |
| Regime segmentation (by year, by ATR regime) | FAIL (2022 −1.0) | mixed (2023 negative) |
| OOS validation | not run (gate) | not run (gate; validation was already used once) |

## Verdict
**Neither ORB variant reaches 1.0, let alone 1.5, without curve-fitting.** No guideline lever (time window, news days,
volatility regime, trend, stop/target) lifts the 2021–22 fit Sharpe to 1.0 in either grid. The levers that help in one
year hurt in the next. orb_atr stays around zero (best full in-sample Sharpe in 48 configs: 0.01). orb_fixed's 0.5–0.6 depends on the
65-pt range filter that, in 2022, passes few days, so it cannot meet the 100-trades/yr floor at all. Its walk-forward pick
fell from 0.99 to a test mean of 0.08. The edge is not there, and spending validation on it would only burn data.
