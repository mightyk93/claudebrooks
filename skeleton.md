# skeleton.md — Project structure and build phases

## Folder structure
```
brooks-bot/
├── CLAUDE.md
├── skeleton.md
├── rules/
│   ├── rulebook.md          # human-readable rules (versioned)
│   ├── params.yaml          # all thresholds, mirrors rulebook
│   └── CHANGELOG.md         # every approved rule change
├── data/
│   ├── raw/                 # vendor downloads (Databento etc.), read-only
│   ├── in_sample/           # rule development + labeling
│   ├── validation/          # check refinements
│   └── holdout/             # LOCKED: only `python -m brooks.freeze` (user-triggered) reads it
├── src/
│   ├── data/                # loaders, session tagging, continuous contract roll
│   ├── features/            # EMA20, ATR, bar quality, overlap, session levels
│   ├── detectors/           # strategy registry (v0.13: random_baseline test strategy only)
│   ├── labeling/            # chart snapshots + label CLI / sheet export
│   ├── ml/                  # optional setup-quality scorer (P4)
│   ├── backtest/            # simulator (1m tie-break), metrics, pipeline, HTML report (docs/backtest.md)
│   ├── risk/                # sizing.py (normal + recovery martingale), mffu.py (evaluation + Monte Carlo)
│   ├── archive/             # retired tools (deep research only)
│   └── advisor/             # alert card + Claude critique (P7)
├── labels/labels.csv
├── tests/                   # look-ahead, sizing, MFFU rule tests
├── reports/                 # run outputs (version + config hash)
└── logs/llm/
```

## Data split (MNQ 1-min, resampled to 5-min / 15-min)
| Set | Period (example — adjust to data bought) | Use |
|---|---|---|
| In-sample | 2021-01 → 2024-12 | Build detectors, label, refine |
| Validation | 2025-01 → 2026-06 | Check each refinement; no labeling |
| Holdout | 2026-07-01 → last date available | Run once, automatically, after the user freezes |

## Phases and done-criteria
| Phase | Work | Done when |
|---|---|---|
| **P0 Data** | Buy MNQ 1-min OHLCV (Databento), build continuous contract, session tags (Asia, London, NY), economic calendar | Data loads; sessions and roll dates verified on 5 sample days |
| **P1 Features + detectors** | Features from rulebook §1–2; three detectors from §3 | Look-ahead tests pass; detectors fire on ≥10 hand-checked examples each |
| **P2 Labeling tool** | Chart snapshot per setup; export to label sheet; A / B / bad grades | 200+ in-sample setups labeled by you |
| **P3 Refinement loop** | Claude reviews disagreements, proposes changes; you approve; re-run on validation | Agreement ≥70% with your grades; validation expectancy not worse than previous version |
| **P4 ML scorer (optional)** | LightGBM on bar features → setup quality score, trained on in-sample only | Beats rules-only on validation; else drop it |
| **P5 Freeze** | Validation gate passed → the **user** runs `python -m brooks.freeze` | params `frozen: true`, rulebook FROZEN, CHANGELOG entry; no edits after |
| **P6 Holdout** | Runs automatically inside the freeze, once: both exit variants, cost stress, slices, monthly summary, MFFU Monte Carlo (docs/backtest.md §5) | Holdout gate (§ below) |
| **P7 Paper alerts** | Live alerts to phone, Claude critique attached, manual sim trades 4–6 weeks | Live stats within backtest range |

## Go / no-go gates (rules v0.13, `docs/backtest.md` §6)
**Validation gate** (before the freeze): ≥ 75 validation trades; net expectancy > 0R on validation and in-sample; ≥ −0.05R at 2-tick slippage (the without-top-2 check was removed in v0.13.8; still reported); MC pass rate at `mc_size` (normal or a user-chosen fixed N MNQ) ≥ random baseline at the same sizing + 5 points, waivable only on user approval (v0.13.9).

**Holdout gate** (automatic after the freeze, v0.13.11): trades ≥ 5 if target > 2R, ≥ 12 if 1–2R, ≥ 20 if ≤ 1R; median net R per trade without the best 2 and worst 2 > 0; share of trades hitting the full target ≥ 1 ÷ (1 + target R) (v0.13.12); max drawdown < $2,000 at normal sizing. **Pass → start the MFFU Pro 50K evaluation** (normal sizing, max 3 MNQ; a human places every order).
