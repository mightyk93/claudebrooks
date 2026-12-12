# claudebrooks — Brooks Swing Advisor (MNQ / MFFU)

A rule engine finds Al Brooks–style swing setups on MNQ 5-min. Claude only critiques them, and **a human places every order**.
Read `CLAUDE.md` (hard rules), `skeleton.md` (phases), `rules/rulebook.md` (rules v0.1) and `docs/research_report.md` (background).

## Status (2026-12-12): rules v0.5, no tradable edge found yet
Per-strategy results: `strategies/README.md`. See `docs/evidence_log.md` for every result and the decision (option C: alert/journal advisor, no evaluation fee on current rules). Only S1 is positive on in-sample and validation, with 12 trades in 5.5 years. S2/S3/OR1/OR2/S4 are off.

### Original baseline checklist
- [x] Rulebook v0.1 + `rules/params.yaml` (all thresholds) + CHANGELOG
- [x] Features: EMA20, ATR14, bar quality, trend/range regime, 15-min bias, session levels
- [x] Detectors: S1 H2/L2 after breakout, S2 wedge, S3 failed breakout (long logic, mirrored for shorts)
- [x] Filters (window, context, stop width, news blackout), bar simulator (fixed 3R / scale-out), costs, slippage stress
- [x] Deterministic sizing + MFFU Pro 50K eval simulator + Monte Carlo
- [x] Tests: look-ahead (truncation + future-shock), sizing, MFFU, simulator, holdout lock
- [x] P0: MNQ 1-min data (Databento), continuous contract, sessions/rolls verified on 5 days — see `docs/P0_data_checks.md`
- [x] Calendars: `config/cme_early_close.csv` (observed 2021–2026H1, rule-based after), `config/news_calendar.csv` (FOMC + minutes; CPI/NFP pending)
- [ ] P1: hand-check ≥10 real examples per detector (gallery: `reports/p1_examples.html`, built locally)
- [ ] P2 labeling charts · P3 refinement loop · P5 freeze · P6 holdout · P7 paper alerts + Claude critique

## Paper trading the ORB
`docs/paper_trading_orb.md` — cockpit page `docs/orb_cockpit.html` (ticket, ladder, kill switch, journal) — `python -m brooks.paper plan|manage|log|summary` (rules v0.6, forward test only).

## Quick start
```bash
pip install -e ".[dev]"
pytest
python -m brooks.data.unpack data/raw/<databento-download>   # -> data/{in_sample,validation,holdout}/mnq_1m.parquet
python -m brooks.run --data data/in_sample/mnq_1m.parquet [--news config/news_calendar.example.csv] [--mode scale] [--export-labels]
```
Input: CSV/Parquet with `ts_event` (UTC, bar open), `open, high, low, close[, volume]`. Each run writes `reports/run_<time>_<config hash>.json`.

Holdout data (`data/holdout/`) is refused unless `params.yaml` is frozen **and** `--run-holdout` is passed.
Market data, reports and LLM logs are git-ignored.
