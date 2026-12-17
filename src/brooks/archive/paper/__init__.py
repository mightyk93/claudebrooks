"""ARCHIVED (rules v0.13): ORB fade + midday box paper-trading tools from rules v0.11/v0.12.

Use only during a deep-research phase the user starts on trading strategies. Not part of
the active pipeline, the cockpit or the rulebook. Thresholds come from the frozen snapshot
params_v0_12.yaml merged over the live instrument/costs blocks.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from brooks.config import load_params

SNAPSHOT = Path(__file__).with_name("params_v0_12.yaml")


def load_archive_params() -> dict:
    p = load_params()
    with open(SNAPSHOT) as f:
        p.update(yaml.safe_load(f))
    return p
