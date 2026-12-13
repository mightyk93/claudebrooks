# Drat A (HA doji reversal) — Sharpe refinement (research only)

**Verdict: no edge. The best walk-forward test-year Sharpe averages −1.07. Validation was not run, and nothing here proposes a rule change.**

## Method
- Engine: `refine_sharpe.py` is a parameterised copy of `drat_trama_shared/08` `setup_a` (HA, TRAMA, prep and mirror imported from 08). It keeps the same daily limits (2 trades, 2 losses, no overlap) and the same $125-risk sizing (max 30 MNQ). With default parameters it reproduces `strategy_metrics.run_drat_a` trade for trade (asserted at runtime).
- Metrics: annualised Sharpe from **daily net $ P&L** over the 1,031-day uniform RTH universe, zero days included, Rf = 0, P&L in $ and not % returns. Sortino uses downside deviation of daily P&L. Calmar = mean daily $ × 252 / |max DD of daily equity|.
- Costs: $1.20 RT per micro plus 1 tick per stop-order fill. Stress uses 2 ticks.
- Grid: **48 pre-registered configurations** (24 on 1m, 24 on 5m), all logged in the JSON. Levers:
  - entry window (10:00–15:00, 09:35–11:30, 10:00–12:00). The baseline already skips 09:30–09:35.
  - news-day skip (FOMC, FOMC minutes, CPI, NFP)
  - prior-day ATR14 percentile in a trailing 252-day window (≥ 0.33 or ≤ 0.67)
  - prior-day close vs daily EMA20 (trade with the trend)
  - TRAMA200 side filter, as used for Drat B
  - targets: TRAMA with minimum 1R, fixed 1R, fixed 1.5R
  - minimum stop of 0.02 or 0.04 × prior-day ATR, a commission-drag lever (guideline §4A)
  - 10 stacked combinations
- Selection: the best 2021–22 Sharpe among configs with ≥ 100 trades in each fit year. It is tested on 2023 and 2024 with no re-tuning. A rolling version fits on 2022–23 and tests on 2024.

## Baseline vs best (in-sample 2021–2024)
| | trades/yr | Sharpe | Sortino | Calmar | PF | win | $/trade | Sharpe at 2× slip |
|---|---|---|---|---|---|---|---|---|
| Baseline 1m | 502 | −4.22 | −5.11 | −0.24 | 0.63 | 53.7% | −17.7 | −4.90 |
| Chosen: 1m news + trend EMA20 + TRAMA200 + min stop 0.04 ATR | 119 | −1.29 | −1.53 | −0.24 | 0.73 | 66.0% | −7.9 | −1.59 |

- Walk-forward of the chosen config:
  - Fit Sharpe on 2021–22 was −1.55. The test years gave **2023: −0.30** (138 trades) and **2024: −1.83** (124 trades), a mean of **−1.07**.
  - The rolling fit on 2022–23 picked the same config, which scored −1.83 on 2024.
- Per-year Sharpe: 2021 −2.28, 2022 −0.78, 2023 −0.30, 2024 −1.83. Long trades scored −1.05 and short trades −0.75.
- ±10% nudges ranged from −0.70 to −1.80, so none collapsed, but every one stayed negative. The minimum-stop threshold is the most sensitive: −1.80 at −10% and −0.70 at +10%.
- The best in-sample grid rows overall:
  - 5m TRAMA200 + min RR 1, Sharpe −1.35, but only 52 trades a year
  - 5m news + trend + 1.5R, Sharpe −1.49
  - 1m chosen config, Sharpe −1.29

  No configuration out of the 48 was positive in-sample.

## Guideline checklist
| Item | Result |
|---|---|
| Sharpe ≥ 1.0 (backtest baseline 1.5) | FAIL (best −1.29 in-sample, −1.07 in the walk-forward tests) |
| Sortino > 2, PF > 1.5, Calmar > 2 | FAIL (−1.53 / 0.73 / −0.24) |
| ≥ 100 trades/yr | PASS (119/yr), but only just, and only after filtering |
| Slippage ×2 stress stays > 1.0 | FAIL (−1.59) |
| Walk-forward holds | FAIL (both test years negative) |
| ±10% parameter stability | PASS for smoothness (no collapse), but the level is negative everywhere |
| Regime segmentation (per year, vol filters) | FAIL (negative in every year and in both vol halves) |
| OOS validation | NOT RUN (gate: walk-forward test mean must be ≥ 1.0) |

## Why it fails
The 1m doji stop is tiny, and on 5m most of the edge is eaten by the bar range. In both cases the average win is a fraction of a point-sized move, so commission plus slippage outweighs it (guideline §4A). Wider-stop and trend filters cut the loss by about 70%, but no lever turns the gross edge positive. Drat A should stay at "No edge".

Note: as the brief required, this run writes nothing to `reports/`. Its config and params are stored in `refine_sharpe_results.json`.
