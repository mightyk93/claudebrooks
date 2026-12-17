"""RANDOM BASELINE — a test strategy, not a trading strategy (rules v0.13).

Proves the backtest pipeline end to end and measures the "no-edge" result that every
real strategy must beat (validation gate: MC pass rate >= baseline + margin).

Each closed 5m bar draws two uniform numbers from a seeded generator, in bar order, so
the draws for bar i never depend on bars after i (closed bars only, truncation safe).
If u < signal_prob: long (v < 0.5) = stop entry 1 tick above the signal bar high, stop
1 tick below its low; short = mirror. Same orders/filters/exits as any strategy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, tick
from brooks.features.core import build_features

NAME = "RANDOM_BASELINE"
BLOCK = "random_baseline"


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    f = build_features(df, p, with_levels=False)
    rng = np.random.default_rng(q["seed"])
    uv = rng.random((len(f), 2))        # row i = bar i: prefix-stable under truncation
    u, v = uv[:, 0], uv[:, 1]
    H, L, A = (f[c].to_numpy() for c in ("high", "low", "atr"))
    reg, htf = f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    t = tick(p)
    out = []
    for i in range(len(f)):
        if np.isnan(A[i]) or u[i] >= q["signal_prob"] or H[i] - L[i] < q["min_range_ticks"] * t:
            continue
        d = 1 if v[i] < 0.5 else -1
        entry, stop = (H[i] + t, L[i] - t) if d == 1 else (L[i] - t, H[i] + t)
        out.append(Setup(NAME, d, i, f.index[i], float(entry), float(stop), float(A[i]), str(reg[i]), float(htf[i])))
    return out
