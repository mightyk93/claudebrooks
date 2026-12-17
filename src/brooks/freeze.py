"""Freeze the rules (USER-TRIGGERED ONLY) and run the holdout automatically, once.

  python -m brooks.freeze

Refuses unless reports/validation_status.json says the validation gate PASSED for exactly the
current rules (config hash). Then: params.yaml frozen: true, rulebook tagged FROZEN, CHANGELOG
entry, holdout run (2026-07-01 -> last date in data/holdout), monthly summary, holdout gate.
Holdout gate PASS -> start the MFFU Pro 50K evaluation (a human places every order).
CLAUDE.md rule 3: Claude runs this only when the user says "freeze".
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date

from brooks.backtest import pipeline as pl
from brooks.config import PARAMS_PATH, ROOT, config_hash, load_params

RULEBOOK = ROOT / "rules" / "rulebook.md"
CHANGELOG = ROOT / "rules" / "CHANGELOG.md"


def freeze() -> dict:
    p = load_params()
    if not pl.VALIDATION_STATUS.exists():
        raise SystemExit("Refusing to freeze: run `python -m brooks.run validate` first.")
    st = json.loads(pl.VALIDATION_STATUS.read_text())
    if not st.get("passed"):
        raise SystemExit(f"Refusing to freeze: the validation gate did not pass ({st.get('status')}).")
    if st.get("config_hash") != config_hash(p):
        raise SystemExit("Refusing to freeze: the rules changed since the validation run. Run validate again.")
    if not p.get("frozen"):
        txt = PARAMS_PATH.read_text()
        PARAMS_PATH.write_text(re.sub(r"^frozen: false", "frozen: true", txt, count=1, flags=re.M))
        rb = RULEBOOK.read_text()
        if "FROZEN" not in rb.splitlines()[0]:
            first, rest = rb.split("\n", 1)
            first = first.replace("(DRAFT, not frozen)", "").rstrip() + f" — FROZEN {date.today()}"
            RULEBOOK.write_text(first + "\n" + rest)
        with open(CHANGELOG, "a") as f:
            f.write(f"\n## v{p['version']} FROZEN — {date.today()}\nUser triggered the freeze after the validation gate passed "
                    f"({', '.join(st['candidates_passed'])}; config {st['config_hash']}). Holdout runs once.\n")
        p = load_params()
    rep = pl.run_holdout(p)
    print(pl.monthly_table(rep, "holdout"))
    print()
    print(pl.gate_text(rep["gate"]))
    if rep["gate"]["status"] == "pass":
        print("\n*** HOLDOUT PASSED: start the MFFU Pro 50K evaluation (normal sizing, max 3 MNQ; you place every order). ***")
    print(f"\nReport: {rep['files']['html']}")
    return rep


if __name__ == "__main__":
    freeze()
    sys.exit(0)
