# Strategies — one folder per setup, by name

Each folder has a `README.md` with the definition tested, status and in-sample / validation results. Scripts live next to the strategy that they test. Detector code stays in `src/brooks/detectors/` (importable package); thresholds in `rules/params.yaml`. Master evidence log: `docs/evidence_log.md`.

| Folder | Source | Status |
|---|---|---|
| `brooks_s1_h2l2_breakout` | Brooks | On; positive but only 12 trades in 5.5 y |
| `brooks_s2_wedge` | Brooks | Paused; negative |
| `brooks_s3_failed_breakout` | Brooks | No edge (in-sample) |
| `brooks_or1_opening_reversal` | Brooks | Off; failed validation |
| `brooks_or2_orb_pullback` | Brooks | Off; rejected |
| `brooks_s4_ema_trap` | Brooks | Off; failed validation |
| `drat_a_ha_doji_reversal` | Drat PDF | Research; negative |
| `drat_b_trama_quick_reversal` | Drat PDF | Research; failed validation |
| `drat_c_ssl_ob_sweep` | Drat PDF / SMC | Research; negative in-sample |
| `playbook_orb_15m` | User MFFU playbook | Research; fixed-pt version break-even on validation; ATR version negative in-sample |
| `playbook_vwap_ema21_pullback` | User MFFU playbook | Research; negative in-sample |
| `user_ict_fvg_silver_bullet` | User ICT strategy | Rejected; negative in-sample and validation |
| `playbook_shared` | — | Shared script for the playbook setups |
| `drat_trama_shared` | — | Shared scripts for A/B/C |
| `_cross_strategy` | — | Multi-setup search scripts (S1-wide/S3, opening range, all setups at 1.5R) and `metrics/`: uniform metrics for every strategy |
