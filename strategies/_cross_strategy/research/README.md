# Research scripts

Cross-strategy scripts (S1-wide/S3, opening range, all setups); per-strategy scripts are in their own `strategies/<name>/research/`. Numbers are in `docs/evidence_log.md`, numbered in the order they were run.
Run from the repo root with the data files in place (`data/in_sample/`, `data/validation/`; built by
`python -m brooks.data.unpack`). Market data is not in the repo.

They were run against specific rule versions (see the log); re-running on a later `params.yaml`
will give different numbers. Scripts 01 and 02 patch parameters in memory, so they still reproduce the
variants they describe. Never point any of them at `data/holdout/`.
