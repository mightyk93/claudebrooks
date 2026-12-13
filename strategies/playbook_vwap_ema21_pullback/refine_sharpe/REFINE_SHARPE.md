# VWAP + 21 EMA pullback: Sharpe refinement (research only, no rule change)

Script: `refine_sharpe.py` (about 20 s; prints everything). Results: `refine_sharpe_results.json` (aggregates only).
Data: in-sample 2021-2024 only. Validation was **not** run because the gate failed. Holdout was never read.

## Method
- The script imports the signal code from `playbook_shared/11_playbook_backtest.py` without editing it. The day loop is re-implemented so filters act on candidate signals before the day rules are applied. The 1m path gets a slippage parameter. With all filters off, the script reproduces the headline exactly: 1,130 trades, -$17,323.5, Sharpe -1.978. This is asserted in code.
- Metrics: daily net $ (3 MNQ, $1.20 RT per micro, 1 tick slippage on market entry and on stop exits), with zero-P&L days included, over the uniform RTH universe of 1,031 days. Rf = 0, because P&L is in $ and there is no capital base. Sharpe and Sortino are annualised with sqrt(252). Calmar = mean daily P&L x 252 / |max DD of daily equity|. The stress test uses 2 ticks of slippage.
- Pre-registered grid: **48 configs** run, against a cap of 60 (54 maximum allowed).
  - Stage 1 is 36 configs: entry window {10:00-14:00, 10:00-12:00, 10:30-13:00} x news filter {off, skip FOMC/CPI/NFP days} x volatility filter {off, skip prior-day ATR14 percentile > 0.67, skip < 0.33; percentile over a trailing 120 days using past data only} x trend filter {off, trade only in the direction of prior-day close vs daily EMA20}.
  - Stage 2 applies 6 exit variants (15/25, 15/45, 20/40 max 25, 20/60 max 25, 12/36 max 16, fixed 15/30) to the best stage-1 filter set of each fit window.
  - The guideline's "skip 09:30-09:35" lever does not apply here, because entries already start at 10:00.
- Selection: the highest Sharpe on the fit window, provided the config has at least 100 trades in every fit year. Fixed walk-forward: fit on 2021-22, then test 2023 and 2024 separately. Rolling: fit 2021-22 and test 2023; fit 2022-23 and test 2024.

## Baseline vs chosen (all in-sample)
| | Sharpe | Sortino | Calmar | PF | Trades/yr | Win % | $/trade | Sharpe at 2x slippage |
|---|---|---|---|---|---|---|---|---|
| Baseline 15/30, skip > 20 | -1.98 | -2.53 | -0.24 | 0.78 | 276 | 31.0 | -15.3 | -2.14 |
| Chosen: news on, trend on, fixed 15/30 | -0.84 | -1.13 | -0.22 | 0.88 | 183 | 32.2 | -7.8 | -1.00 |

- The best in-sample Sharpe of any of the 48 configs is -0.68. **No config is positive.**
- Walk-forward test Sharpes:
  - Fixed walk-forward: 2023 = -1.23, 2024 = -0.68.
  - Rolling: the 2022-23 fit picks news on + skip high volatility + fixed 15/30, which then scores -1.88 on 2024.
  - **Mean of the test Sharpes = -1.26.**
- Robustness:
  - Nudging the chosen config by ±10% gives Sharpe between -0.96 and -0.50. It is smooth, but negative throughout.
  - By year: 2021 -1.61, 2022 +0.18, 2023 -1.23, 2024 -0.68.
  - Long side: -1.04. Short side: +0.01 (245 trades, PF 1.00).

## Guideline checklist
| Item | Result |
|---|---|
| Sharpe ≥ 1.0 (backtest target 1.5) | FAIL (-0.84 chosen, -1.98 baseline) |
| Sortino > 2, Calmar > 2, PF > 1.5 | FAIL |
| ≥ 100 trades/yr, 2 regimes | PASS (183/yr, 4 years) |
| Slippage-doubled stress Sharpe > 1.0 | FAIL (-1.00) |
| Walk-forward holds without re-optimisation | FAIL (test mean -1.26; the rolling refit picks a different set) |
| Parameter stability (±10%) | PASS on smoothness only; every nudge is negative |
| Regime segmentation (per year, vol filter) | FAIL (only 2022 is ≥ 0) |
| Out-of-sample validation | NOT RUN (gate: test-year mean ≥ 1.0 not met) |

## Verdict
The filters roughly halve the losses. The trend and news filters remove the worst trades, and a fixed 15-point stop helps. The setup still has no edge. Its win rate of about 31-33% is below the roughly 36% needed to break even at 15/30. No pre-registered config reaches a positive Sharpe in-sample, and the walk-forward test years average -1.26. The strategy cannot be brought to Sharpe 1.0, let alone 1.5, without curve-fitting. I recommend keeping it parked as "no edge". Validation data was not touched.
