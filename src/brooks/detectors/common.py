"""Shared detector plumbing.

Detectors are written LONG-ONLY and run twice: once on the data, once on the
mirrored data (prices negated, high/low swapped), so bear setups are exact
mirrors of bull setups. Detectors scan bars in order and only emit a setup at
the close of its signal bar, using rows <= that bar (closed bars only).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable

import pandas as pd

from brooks.features.core import build_features


@dataclass
class Setup:
    setup: str              # S1_H2L2 / S2_WEDGE / S3_FAILED_BO
    direction: int          # +1 long, -1 short
    signal_idx: int         # positional index of the signal bar
    signal_ts: pd.Timestamp # open time of the signal bar (UTC)
    entry: float            # stop-entry price
    stop: float             # protective stop price
    atr: float
    regime: str
    htf_bias: float
    mm_target: float | None = None
    score: float = 0.0
    info: dict = field(default_factory=dict)

    @property
    def risk_pts(self) -> float:
        return abs(self.entry - self.stop)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["risk_pts"] = self.risk_pts
        return d


def mirror(df: pd.DataFrame) -> pd.DataFrame:
    """Negate prices and swap high/low so bear patterns look like bull patterns."""
    m = df[["open", "high", "low", "close"]].copy()
    m["open"], m["close"] = -df["open"], -df["close"]
    m["high"], m["low"] = -df["low"], -df["high"]
    for c in df.columns:
        if c not in m.columns and c in ("volume", "et", "trading_date", "session"):
            m[c] = df[c]
    return m


def _unmirror(s: Setup) -> Setup:
    s.direction = -1
    s.entry, s.stop = -s.entry, -s.stop
    if s.mm_target is not None:
        s.mm_target = -s.mm_target
    s.htf_bias = -s.htf_bias
    s.info = {k: (-v if isinstance(v, float) and k.endswith("_px") else v) for k, v in s.info.items()}
    return s


def run_both_sides(df: pd.DataFrame, p: dict, detect_long: Callable[[pd.DataFrame, dict], list[Setup]],
                   with_levels: bool = True) -> list[Setup]:
    """df: raw 5-min OHLC (optionally session-tagged)."""
    longs = detect_long(build_features(df, p, with_levels), p)
    shorts = [_unmirror(s) for s in detect_long(build_features(mirror(df), p, with_levels), p)]
    return sorted(longs + shorts, key=lambda s: (s.signal_idx, s.setup, s.direction))


def tick(p: dict) -> float:
    return p["instrument"]["tick_size"]
