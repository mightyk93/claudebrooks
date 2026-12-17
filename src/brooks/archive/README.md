# Archive (rules v0.13)

Retired tools kept for reference. **Use only during a deep-research phase the user starts on trading.**
They are not part of the active pipeline, the cockpit or `rules/rulebook.md`.

| Folder | What | Retired |
|---|---|---|
| `paper/` | ORB fade (v0.11) + midday box (v0.12) paper-trading CLI: `python -m brooks.archive.paper {plan,manage,log,summary,midday}`. Thresholds: `paper/params_v0_12.yaml` (frozen snapshot). Guide: `docs/archive/paper_trading_orb.md`. Tests: `tests/archive/`. | v0.13 (2026-12-17) |

Removed detectors (S1 H2/L2, S2 wedge, S3 failed breakout, OR1, OR2, S4 EMA trap) are not archived as code:
check out branch `claude/rules-v0.12` to rerun them or the research scripts under `strategies/`.
