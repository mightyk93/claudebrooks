# S2 — Wedge reversal (Brooks)

**Status:** paused (`s2_wedge.enabled: false`, v0.5). Negative at every target in-sample and validation.

- Code: `src/brooks/detectors/wedge.py` · User filters W1–W3 tested, none helped.

| Target | In-sample (~171) | Validation (48) |
|---|---|---|
| 3R | 23%, −0.285R | 21%, −0.245R |
| 2R | 31%, −0.185R | 29%, −0.150R |
| 1R | 46%, −0.123R | 42%, −0.191R |
| Scale-out | 46%, −0.188R | 42%, −0.118R |

User grades: `labels/labels.csv` (10 setups). Scripts: `research/`.
