# CHANGELOG — rules

| Version | Date | Change | Reason | Data used | Approved |
|---|---|---|---|---|---|
| 0.1 | 2026-12-11 | Baseline rulebook + params.yaml created | Initial draft from research report | none | user (baseline) |
| 0.1 | 2026-12-11 | Clarifications only (no threshold changes): overlap-ratio definition, doji = body < 0.50, §7 implementation notes | Needed to code v0.1 | none | user (2026-12-11) |
| 0.1 | 2026-12-11 | Data handling only (no trading-rule change): `data_split` dates and `roll` method added to params.yaml | P0 data build | none | user (P0) |
| 0.2 | 2026-12-11 | Regime: trend overlap < 0.60 (was 0.50), range overlap ≥ 0.66 (was 0.60) | MNQ 5-min 20-bar overlap is 0.54–0.66 (5th–75th pct); old 'trend' covered 0.4% of RTH bars, so S1 almost never fired (1 in 4 yrs). New mix 15% trend / 49% range / 36% unclear. Filtered setups: S1 0→9, S2 245→212, S3 656→580 | in-sample 2021–2024 | user (2026-12-11) |
| 0.3 | 2026-12-11 | S1 exits: 2 h time exit; scratch at entry+0.5 after >6 closes between stop and entry | User rule. Before/after (fixed 3R, costs): window 09:30–11:30 in-sample 9 trades +6.3R → +4.9R, validation 3 trades +0.9R → +2.5R; widened window 09:30–14:00 in-sample 18 trades +6.3R → +6.2R, validation 6 trades −2.2R → −0.6R. Scratch rule never triggered (0 of 36). Too few trades to call either way | in-sample + validation | user (2026-12-11) |
| 0.4 | 2026-12-11 | S1 stop: if (breakout start → pullback extreme) ≥ 4 × pullback, stop 1 tick beyond pullback extreme (C4). C1 tested and rejected | Total R in-sample+validation: 09:30–11:30 +7.4R → +9.5R; window widened to 14:00 +5.6R → +7.7R; all gain in-sample (no validation trade met the condition). C1 (pullback ≤ 3.0 ATR) only helped the trade it was fitted to and lost 2.0R with the wider window | in-sample + validation | user (2026-12-11) |
| 0.5 | 2026-12-12 | S2 wedge paused (`enabled: false`); per-setup enable flags added | S2 negative at every target: 3R −0.29/−0.25R, 2R −0.19/−0.15R, 1R −0.12/−0.19R, scale-out −0.19/−0.12R per trade (in-sample/validation), 1R win rate < 50% | in-sample + validation | user (2026-12-12) |
