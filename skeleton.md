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
│   ├── processed/           # unpacked, cleaned 1-min file (mnq_1m.parquet)
│   ├── in_sample/           # rule development + labeling
│   ├── validation/          # check refinements
│   └── holdout/             # LOCKED until rules frozen
├── src/
│   ├── data/                # loaders, session tagging, continuous contract roll
│   ├── features/            # EMA20, ATR, bar quality, overlap, session levels
│   ├── detectors/           # h2l2_breakout.py, wedge.py, failed_breakout.py
│   ├── labeling/            # chart snapshots + label CLI / sheet export
│   ├── ml/                  # optional setup-quality scorer (P4)
│   ├── backtest/            # trade simulator, costs, scale-out logic
│   ├── risk/                # sizing.py, mffu.py (prop-rule simulator)
│   └── advisor/             # alert card + Claude critique (P7)
├── labels/labels.csv
├── tests/                   # look-ahead, sizing, MFFU rule tests
├── reports/                 # run outputs (version + config hash)
└── logs/llm/
```

## Data split (MNQ 1-min, resampled to 5-min / 15-min)
| Set | Period (example — adjust to data bought) | Use |
|---|---|---|
| In-sample | 2022-01 → 2024-12 | Build detectors, label, refine |
| Validation | 2025-01 → 2026-06 | Check each refinement; no labeling |
| Holdout | 2026-07 → 2026-12 | Touched once, after freeze |

## Phases and done-criteria
| Phase | Work | Done when |
|---|---|---|
| **P0 Data** | Buy MNQ 1-min OHLCV (Databento), build continuous contract, session tags (Asia, London, NY), economic calendar | Data loads; sessions and roll dates verified on 5 sample days |
| **P1 Features + detectors** | Features from rulebook §1–2; three detectors from §3 | Look-ahead tests pass; detectors fire on ≥10 hand-checked examples each |
| **P2 Labeling tool** | Chart snapshot per setup; export to label sheet; A / B / bad grades | 200+ in-sample setups labeled by you |
| **P3 Refinement loop** | Claude reviews disagreements, proposes changes; you approve; re-run on validation | Agreement ≥70% with your grades; validation expectancy not worse than previous version |
| **P4 ML scorer (optional)** | LightGBM on bar features → setup quality score, trained on in-sample only | Beats rules-only on validation; else drop it |
| **P5 Freeze** | Tag rulebook vX.Y as frozen; lock params | CHANGELOG entry "FROZEN"; no edits after |
| **P6 Backtest** | Holdout run with costs, 1R/3R and scale-out variants, by setup and regime; remove top 2 trades test; MFFU Monte Carlo | Report: expectancy (R), win rate, max losing streak, Pro 50K pass/fail/timeout odds |
| **P7 Paper alerts** | Live alerts to phone, Claude critique attached, manual sim trades 4–6 weeks | Live stats within backtest range |

## Go / no-go gate for buying Pro 50K
- Holdout expectancy ≥ +0.15R per trade after costs
- ≥100 holdout trades
- Pro 50K Monte Carlo pass odds ≥ 60% at chosen risk
- Paper-trading results consistent with backtest
