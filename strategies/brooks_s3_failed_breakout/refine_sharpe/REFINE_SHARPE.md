# S3 failed breakout: Sharpe refinement (research only, no rule change)

**Method.** `refine_sharpe.py` uses the same pipeline as `strategy_metrics.py` `run_brooks` (detect, then apply_filters, then simulate; $125-risk sizing with a minimum of 1 MNQ; $1.20 RT plus 1 tick per side). Parameters are changed only in code; `params.yaml` and `src/` are untouched. Sharpe is computed from daily net $ P&L over the 1,031-day RTH universe, with zero on no-trade days, Rf = 0 and a factor of sqrt(252). Sortino uses downside deviation. Calmar = mean daily $ x 252 / |max daily-equity DD|. Stress = 2 ticks per side. `data/holdout/` was never read.

**Grid (pre-registered, 60 configs, all logged in the JSON).**
- A (16): target {1, 1.5, 2, 3}R x skip 09:30-09:35 {N, Y} x no entries on FOMC/CPI/NFP days {N, Y}.
- B (32): target x trend filter {off, with, counter} x vol filter {off, skip low tercile, skip high tercile}, excluding off/off. Open skip and news filter are on.
  - Trend: prior-day RTH close vs daily EMA20.
  - Vol: prior-day ATR14 percentile over a trailing 252 days.
- C (12): target x entry window end {11:00, 13:00, 15:00}. Open skip and news filter are on.

**Selection.** Pick the best Sharpe on 2021-22 among configs with >= 100 trades/yr, then test 2023 and 2024 with no re-tuning. Rolling folds: fit 2021-22 and test 2023; fit 2022-23 and test 2024.

| | Baseline (3R, 09:30-11:30) | WF pick (#50: 1R, 09:35-15:00, news days off) |
|---|---|---|
| IS Sharpe / Sortino / Calmar | -0.90 / -1.50 / -0.22 | -0.93 / -1.23 / -0.20 |
| PF, trades/yr, win, $/trade | 0.81, 106, 25%, -$14.0 | 0.88, 231, 49%, -$6.0 |
| Stress Sharpe (2 ticks) | -1.00 | -1.17 |
| Walk-forward test Sharpe | n/a | 2023 -0.34, 2024 -2.91 (mean -1.63). Rolling mean -0.76 (fold 2 picked #8, 2R baseline window: 2024 -1.17) |

**Findings**
- The open skip had no effect: no S3 signal bar closes at 09:35.
- The FOMC/CPI/NFP day filter alone pushes the 11:30 window below 100 trades/yr.
- Trend and vol filters cut trades to 32-72 per year, so all of them fail the trade floor. None of them reached an IS Sharpe above 0.17 either. The best IS Sharpe in the whole grid was #37 (2R, counter-trend): 0.17 at 48 trades/yr.
- No config has a positive Sharpe in every year.
- Robustness of the pick: nudging the stop or target by +-10% gives a Sharpe between -0.50 and -1.08. Per-year Sharpes are -0.65, +0.14, -0.34 and -2.91. Long -0.62, short -0.69.

| Guideline check | Result |
|---|---|
| Sharpe >= 1.0 (backtest 1.5) | FAIL (best eligible IS -0.31; best of all 60: 0.17) |
| Sortino > 2, PF > 1.5, Calmar > 2 | FAIL |
| Stays >= 1.0 with doubled slippage | FAIL |
| >= 100 trades/yr | PASS for the pick (231/yr) |
| Walk-forward holds across rolling windows | FAIL (test means -1.63 anchored, -0.76 rolling) |
| Parameter stability +-10% | Smooth, but uniformly negative |
| Validation (OOS) | Not run: gate is a WF test mean >= 1.0, actual -1.63 |

**Verdict.** S3 cannot be refined to a Sharpe of 1.0, let alone 1.5, with guideline-motivated levers. The edge is negative across every target, filter and window in the grid and in every year except 2022/2023 noise. I recommend keeping S3 at "no edge". Validation data was not touched.
