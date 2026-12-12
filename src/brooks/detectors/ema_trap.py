"""S4 — Second-leg trap at EMA20 in a trend (long logic, mirrored for shorts). [B idea, G thresholds]

1. Trend: EMA20 rose >= s4.min_ema_slope_atr x ATR over s4.slope_bars bars, and the 15-min bias is up.
2. Leg: a new s4.leg_lookback-bar high starts the count (LEG).
3. Two-legged pullback by bar highs: lower high -> PB1, higher high -> H1 (BOUNCE),
   lower high again -> PB2 (second leg down).
4. Signal: in PB2, a bull signal bar (rulebook §2) whose low came within
   s4.ema_touch_atr x ATR of EMA20 (or below it) and that closes above EMA20.
5. Resets: close below EMA20 - s4.max_below_ema_atr x ATR (trend failed); a new high (back to LEG).
6. Entry 1 tick above the signal bar; stop 1 tick below the lower of signal bar low and
   pullback low. One setup per leg.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "S4_EMA_TRAP"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p["s4_ema_trap"]
    H, L, C, E, A = (f[c].to_numpy() for c in ("high", "low", "close", "ema", "atr"))
    sig, reg, htf = f["bull_signal"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    lb, sb = q["leg_lookback"], q["slope_bars"]
    prior_hi = pd.Series(H).shift(1).rolling(lb, min_periods=lb).max().to_numpy()
    t = tick(p)
    out: list[Setup] = []
    state, pb_low = None, np.inf
    for i in range(max(lb, sb), len(f)):
        a = A[i]
        if np.isnan(a):
            continue
        if not np.isnan(prior_hi[i]) and H[i] > prior_hi[i]:
            state, pb_low = "LEG", np.inf
            continue
        if state is None:
            continue
        if C[i] < E[i] - q["max_below_ema_atr"] * a:
            state = None
            continue
        up, down = H[i] > H[i - 1], H[i] < H[i - 1]
        if state != "LEG":
            pb_low = min(pb_low, L[i])
        if state == "LEG" and down:
            state, pb_low = "PB1", L[i]
        elif state == "PB1" and up:
            state = "BOUNCE"
        elif state == "BOUNCE" and down:
            state = "PB2"
        if state == "PB2":
            trend = (E[i] - E[i - sb]) >= q["min_ema_slope_atr"] * a and htf[i] > 0
            if trend and sig[i] and L[i] <= E[i] + q["ema_touch_atr"] * a and C[i] > E[i]:
                out.append(Setup(setup=NAME, direction=1, signal_idx=i, signal_ts=f.index[i], entry=H[i] + t,
                                 stop=min(L[i], pb_low) - t, atr=float(a), regime=str(reg[i]), htf_bias=float(htf[i]),
                                 info={"pullback_low_px": float(pb_low), "ema_px": float(E[i])}))
                state = None
            elif up:
                state = None   # second leg ended without a qualifying signal
    return out


def detect(df: pd.DataFrame, p: dict, with_levels: bool = False) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels)
