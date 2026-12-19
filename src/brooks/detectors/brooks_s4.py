"""S4_EMA_TRAP — Second-leg trap at EMA20 in a trend (long logic, mirrored for shorts). Ported from rules v0.12.

Source: branch claude/rules-v0.12, src/brooks/detectors/ema_trap.py + rules/params.yaml block s4_ema_trap.
Entry logic is a verbatim port; thresholds come from params block `s4_ema_trap`.

Trend     EMA20 rose >= min_ema_slope_atr x ATR over slope_bars bars, and the 15-min bias is up (checked at signal).
Leg       a new leg_lookback-bar high starts the count (LEG).
Pullback  by bar highs: lower high -> PB1, higher high -> BOUNCE (H1), lower high again -> PB2.
Signal    in PB2, a bull signal bar whose low came within ema_touch_atr x ATR of EMA20 (or below) and that
          closes above EMA20. Entry 1 tick above (stop order); stop 1 tick below min(signal low, pullback low).
Resets    close below EMA20 - max_below_ema_atr x ATR; a new high (back to LEG); an up bar in PB2 without a
          qualifying signal. One setup per leg.
Closed bars only: trailing windows, rows <= i.

DEVIATION: none in entry logic. v0.12 result (README) was at 1.5R, window 09:30-11:30; target_r 1.5 here.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "S4_EMA_TRAP"
BLOCK = "s4_ema_trap"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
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
                state = None
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=False)
