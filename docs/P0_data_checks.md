# P0 — Data checks (2026-12-11)

**Source:** Databento batch job `GLBX-20261211-GP4YKMYYJ5`. Dataset GLBX.MDP3, schema `ohlcv-1m`, symbol `MNQ.FUT` (parent: all contracts + spreads), 2021-01-01 → 2026-12-11. Downloaded directly from Databento. All files match the manifest's sha256 hashes. (The earlier Drive copy had ~131 MB of zeroed data and was discarded.)

**Build:** `python -m brooks.data.unpack data/raw/GLBX-20261211-GP4YKMYYJ5`
- Spreads dropped. The front month for each trading day is the outright with the most volume on the prior day, and the series never rolls back.
- Difference back-adjusted at each roll (`roll_adj` column; raw = adjusted − roll_adj).
- Written directly to `data/in_sample/`, `data/validation/`, `data/holdout/` (`mnq_1m.parquet`). The holdout file was written but not inspected.

| Split | Trading dates | 1-min bars |
|---|---|---|
| In-sample | 2021-01-04 → 2024-12-31 | 1,414,744 |
| Validation | 2025-01-01 → 2026-06-30 | 527,802 |
| Holdout | 2026-07-01 → end | not summarised |

**Rolls (in-sample + validation):** 22 quarterly rolls, all in expiry week (e.g. 2022-03-14 H2→M2, 2024-06-17 M4→U4), with no back-and-forth switching. Roll-bar open gaps are 0.25–11.25 pts. Those bars fall at the 18:00 ET reopen, so the gap includes the daily halt.

**Sessions, 5 sample days** (2022-03-14 roll day, 2022-03-15 after the US DST start, 2023-11-06 after the DST end, 2024-06-17 roll day, 2024-11-27 the day before Thanksgiving): each has 276 five-min bars (Asia 108, London 78, RTH 81). RTH runs 09:30–16:10 ET bar opens, with one contract per day.

**Gaps:** no unexpected gaps in-sample. All 30 gaps longer than 75 min are CME holiday early closes (MLK, Presidents, Memorial, Juneteenth, July 4, Labor, Thanksgiving, Christmas). These dates feed the holiday half-day calendar.

**Open for P1:** news calendar (FOMC, minutes, NFP, CPI) and the holiday calendar file.
