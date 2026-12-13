# Cross-strategy metrics table

`strategy_metrics.py` regenerates the trade list of each strategy's **headline configuration** by importing the
original research code (no strategy logic was rewritten; no rule, `params.yaml` or rulebook change), then writes
`strategy_metrics.json`, which holds aggregates only and no bars. Run it from anywhere:
`python strategies/_cross_strategy/metrics/strategy_metrics.py` (several minutes).

- **Data:** `data/in_sample` (2021–2024) and `data/validation` (2025-01 → 2026-06). `data/holdout/` is never read.
- **Validation** is computed only for strategies that `docs/evidence_log.md` says were already run on it:
  orb_fixed, ict_fvg_sb, drat_b, brooks_s1, brooks_s2, brooks_or1, brooks_or2, brooks_s4. All other rows have `"validation": null`.
- **Costs:** the same costs as each original test ($1.20 RT per micro, 1-tick slippage on stop/market fills; ICT limit
  fills need 1 tick through).

## Metric definitions (identical for every row)
| field | definition |
|---|---|
| trades | closed trades in the split |
| days | uniform RTH day universe: weekday trading dates (18:00 ET roll) with ≥ 1 bar 09:30–16:00 ET → 1,031 in-sample, 384 validation. Every row uses the same count, so `trades_per_week` and `sharpe` are comparable. `script_days` keeps the original script's own day count (997 / 983 / 370 for the playbook, ORB-ATR and ICT scripts); the doc check uses it for $/day |
| win_rate | fraction of trades with net $ > 0 |
| avg_pnl_usd, total_usd | net $ per trade, and the sum |
| sortino | mean daily P&L / downside deviation (RMS of negative days, zero days included) × √252 (docs/mnq_sharpe_guideline.md) |
| calmar | mean daily P&L × 252 / |max DD| |
| worst_trade_usd / best_trade_usd | smallest / largest single-trade net $ |
| max_dd_usd | peak-to-trough of cumulative closed-trade P&L in trade order, with the curve starting at 0 |
| rr | mean winning trade $ / abs(mean losing trade $) |
| sharpe | daily net $ over all `days` (zero on no-trade days): mean / std × √252 |
| trades_per_week | trades / days × 5 |
| pf | gross win $ / gross loss $ |
| avg_r | Brooks and Drat A rows only: mean net R, as the original scripts report it |

## Headline configuration per row
| key | config used | source script |
|---|---|---|
| orb_atr | 13_orb_atr CANDIDATE: range ≤ 0.27 ATR, stop 0.08, target 0.16, BE 0.08, 15-min kill, size min(3, **$175**/stop), the v0.8 paper risk (user choice 2026-12-13). The original $125 headline (−$0.62/day) is in `note_v06_risk125_in_sample`. In-sample only | playbook_shared/13 |
| orb_fixed | ORB A 20/40, 3 MNQ + BE at +20 + 15-min kill, v2 day rule | playbook_shared/12 |
| vwap_ema21 | VWAP/EMA21 15/30, candle-based stop (skip > 20), 3 MNQ. This is the setup used in the "playbook combined" row. In-sample only | playbook_shared/11 |
| ict_fvg_sb | BASE, hash db9c0b156c (the trade counts and P&L equal `reports/ict_fvg_sb_*_trades_db9c0b156c.csv`) | user_ict_fvg_silver_bullet/backtest.py |
| drat_a | A, HA doji, **1m** (the first README row), $125 risk, floor(125/((risk+0.5)×2)), max 30 MNQ. In-sample only | drat_trama_shared/08 |
| drat_b | B + close > TRAMA200, 5m, **flat 10 MNQ** on both splits. Indicators are computed on in-sample + validation joined, as in 10. The cap15→2 MNQ tier (`reports/b200_validation_trades.csv`) is in `note_cap15_2mnq` | drat_trama_shared/10 |
| drat_c | C2 (SSL sweep + last-down-candle OB + TRAMA20), 5m, flat 10 MNQ. In-sample only | drat_trama_shared/09 (scored via 10) |
| brooks_s1 | current params (v0.4 S1 rules, v0.3 exits), 09:30–11:30, 3R | src/brooks pipeline (02_s1_c1_c4 "C4") |
| brooks_s2 | wedge, 09:30–11:30, 3R (the target in force when it was paused) | 04_s2_targets "3R (current)" |
| brooks_s3 | 09:30–11:30, 3R (params default). In-sample only | 05/07 |
| brooks_or1 | 1.5R (first README row), 09:30–11:30 | 06/07 |
| brooks_or2 | 2R, the only target with both splits documented as a pair | 06 |
| brooks_s4 | 09:30–11:30, 1.5R | 07 |

**Brooks R → $:** the original Brooks tests were scored in R per contract. The $ figures here use the rulebook §5
sizing: `brooks.risk.sizing.contracts(risk=$125 default_risk, stop pts)` = floor($125 / ((stop + 0.5 pt) × $2)),
cap 30, with no loss-streak halving. Net $ = qty × (pnl pts × $2 − $1.20). When the stop is wider than about 62 pts the
sizing returns 0. Those trades are kept at 1 MNQ so the trade set matches the R headline, and the number is recorded as
`trades_sized_up_to_1`. It ranges from 0–18 trades in-sample and 1–11 on validation. R figures (`avg_r`) are therefore exact,
while $ figures depend on this sizing choice.

## Reproduction check
Every row was reproduced (`"reproduced": true`). The regenerated trades, win rate, $/trade, $/day or total, PF and
documented max DD all match the README / evidence-log headline within 5%. **No mismatch > 5%.** The per-split
comparison is stored under `check` in the JSON. Small differences:
- **max_dd_usd:** this table measures DD trade by trade with the curve starting at 0. The playbook scripts measured it on daily equity,
  so orb_atr shows −$2,327 vs −$2,269 (+2.5%) and vwap_ema21 shows −$17,780 vs −$17,494 (+1.6%). The other DDs match exactly.
- **$/day:** the docs divide by each script's own day count, and the table's `days` uses the uniform universe. Totals are unaffected.
- **brooks_or2 in-sample:** the docs give no 2R trade count (147 is the 1R count). The regenerated 2R run has 147 trades,
  35.4% wins and −0.027R, which matches the documented 35% and −0.03R.
- **brooks_s2 in-sample:** the docs say "≈171". The regenerated run has exactly 171.
