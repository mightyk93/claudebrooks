# S1 — H2/L2 pullback after a breakout (Brooks)

**Status:** enabled in `rules/params.yaml` (`s1_h2l2`, v0.4). Only setup positive on in-sample *and* validation, but only 12 trades in 5.5 years. Not a daily-income system.

- Rules: `rules/rulebook.md` §S1 · Code: `src/brooks/detectors/h2l2_breakout.py`
- Exits (v0.3): 2 h time exit; scratch at entry + 0.5 pt after > 6 closes between stop and entry. Stop rule C4 (v0.4).

| Target | In-sample 2021–24 | Validation 2025–26H1 |
|---|---|---|
| 3R | 9 trades, 56% wins, +0.78R | 3 trades, 67%, +0.84R |
| 2R | 9, 56%, +0.59R | 3, 67%, +0.51R |
| 1.5R | 9, 67%, +0.60R | 3, 67%, +0.34R |

Variants: **S1-wide** (unclear context allowed) 20 trades +0.61R → validation 6 trades −0.27R, rejected. C1 rejected, C4 adopted.
User grades: `labels/labels.csv` (9 setups). Scripts: `research/`. Master log: `docs/evidence_log.md` §3.
