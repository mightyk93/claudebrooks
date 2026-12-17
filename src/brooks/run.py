"""Backtest CLI (rules v0.13, docs/backtest.md).

  python -m brooks.run validate                 # in-sample + validation report and the validation gate
  python -m brooks.run split in_sample          # one split (in_sample | validation), no gate
  python -m brooks.run split validation --no-mc

The holdout cannot be run from here: it runs automatically once the USER freezes the rules
with `python -m brooks.freeze` (allowed only after the validation gate passes).
"""
from __future__ import annotations

import argparse
import json

from brooks.backtest import pipeline as pl
from brooks.config import load_params


def main(argv=None):
    ap = argparse.ArgumentParser(prog="brooks.run")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    sp = sub.add_parser("split")
    sp.add_argument("name", choices=["in_sample", "validation"])
    sp.add_argument("--no-mc", action="store_true")
    a = ap.parse_args(argv)
    p = load_params()
    if a.cmd == "validate":
        rep = pl.validate(p)
        print(pl.gate_text(rep["gate"]))
        if rep["gate"]["status"] == "pass":
            print("\nValidation gate PASSED. When you are ready, freeze the rules yourself:"
                  "  python -m brooks.freeze   (the holdout then runs automatically, once)")
        print(f"\nReport: {rep['files']['html']}")
    else:
        r = pl.run_split(a.name, p, mc=not a.no_mc)
        rep = {"meta": pl._meta(p, a.name), "splits": {a.name: r}}
        j, h = pl.write_report(rep, a.name)
        print(json.dumps({n: s["variants"][r["exit_mode"]]["base"] for n, s in r["strategies"].items()}, indent=1, default=str))
        print(f"\nReport: {h}")


if __name__ == "__main__":
    main()
