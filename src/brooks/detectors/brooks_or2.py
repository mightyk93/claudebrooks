"""OR2_ORB_PULLBACK — Opening-range breakout pullback (long logic, mirrored for shorts). Ported from rules v0.12.

Source: branch claude/rules-v0.12, src/brooks/detectors/opening_range.py (_detect_or2) + rules/params.yaml block
or2_bo_pullback. Entry logic is a verbatim port; thresholds come from params block `or2_bo_pullback`.

1. Opening range = high/low of RTH bars opening before or_end_et.
2. Breakout: a strong bull bar (rulebook §2) closes above the OR high, closing by last_breakout_et.
3. Pullback: a later bar makes a lower high. Any close below the OR midpoint cancels the day.
4. Signal: bull signal bar during the pullback whose low is >= OR high - max_pb_below_or_atr x ATR.
   Entry 1 tick above (stop order); stop 1 tick below min(signal low, pullback low). One per side per day.
Closed bars only: the OR is complete before any bar that uses it; everything uses rows <= i.

DEVIATION: none in entry logic. Old setup name was OR2_BO_PULLBACK. v0.12 never fixed a target (README lists
1R / 1.5R / 2R / 3R in-sample; 3R was best in-sample); target_r 3.0 = the v0.12 orders default.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "OR2_ORB_PULLBACK"
BLOCK = "or2_bo_pullback"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    H, L, C, A = (f[c].to_numpy() for c in ("high", "low", "close", "atr"))
    strong, sig = f["strong_bull"].to_numpy(), f["bull_signal"].to_numpy()
    reg, htf = f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    rth = (f["session"] == "rth").to_numpy()
    open_t = f["et"].dt.time.to_numpy()
    close_t = (f["et"] + pd.Timedelta(minutes=5)).dt.time.to_numpy()
    td = f["trading_date"].to_numpy()
    or_end, last_bo = pd.Timestamp(q["or_end_et"]).time(), pd.Timestamp(q["last_breakout_et"]).time()
    t = tick(p)
    out: list[Setup] = []
    day = None
    or_hi = or_lo = pb_low = np.nan
    state, done = "OR", False
    for i in range(len(f)):
        if not rth[i] or np.isnan(A[i]):
            continue
        if td[i] != day:
            day, or_hi, or_lo, state, done, pb_low = td[i], -np.inf, np.inf, "OR", False, np.inf
        if open_t[i] < or_end:
            or_hi, or_lo = max(or_hi, H[i]), min(or_lo, L[i])
            continue
        if done or not np.isfinite(or_hi):
            continue
        mid = (or_hi + or_lo) / 2
        if state == "OR":
            if strong[i] and C[i] > or_hi and close_t[i] <= last_bo:
                state = "BO"
            continue
        if C[i] < mid:
            done = True
            continue
        if state == "BO":
            if H[i] < H[i - 1]:
                state, pb_low = "PB", L[i]
            else:
                continue
        pb_low = min(pb_low, L[i])
        if sig[i] and L[i] >= or_hi - q["max_pb_below_or_atr"] * A[i]:
            out.append(Setup(setup=NAME, direction=1, signal_idx=i, signal_ts=f.index[i], entry=H[i] + t,
                             stop=min(L[i], pb_low) - t, atr=float(A[i]), regime=str(reg[i]), htf_bias=float(htf[i]),
                             info={"or_high_px": float(or_hi), "or_low_px": float(or_lo),
                                   "pullback_low_px": float(pb_low)}))
            done = True
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=True)
