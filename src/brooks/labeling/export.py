"""Append detected setups to labels/labels.csv for A / B / bad grading (P2)."""
from __future__ import annotations

import csv
from pathlib import Path

from brooks.config import ROOT
from brooks.detectors.common import Setup

LABELS = ROOT / "labels" / "labels.csv"
COLS = ["id", "timestamp", "setup", "version", "detector_grade", "human_grade",
        "claude_grade", "notes", "outcome_R"]


def setup_id(s: Setup) -> str:
    return f"{s.setup}-{'L' if s.direction == 1 else 'S'}-{s.signal_ts:%Y%m%dT%H%M}"


def export(setups: list[Setup], version: str, path: Path = LABELS) -> int:
    existing = set()
    if path.exists():
        with open(path) as f:
            existing = {r["id"] for r in csv.DictReader(f)}
    new = [s for s in setups if setup_id(s) not in existing]
    write_header = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if write_header:
            w.writeheader()
        for s in new:
            w.writerow({"id": setup_id(s), "timestamp": s.signal_ts.isoformat(), "setup": s.setup,
                        "version": version, "detector_grade": "A" if s.score > 0 else "B"})
    return len(new)
