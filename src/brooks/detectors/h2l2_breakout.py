"""S1 — H2 after a strong bull breakout (mirrored for L2). Rulebook §3 S1.

State machine per breakout:
  LEG  -> bar high below prior high starts the pullback          -> PB1
  PB1  -> bar high above prior high = H1                         -> BOUNCE
  BOUNCE -> bar high below prior high starts second leg down     -> PB2
  PB2  -> bull signal bar => emit setup (entry 1 tick above it);
          a bar whose high exceeds prior high = H2 triggered     -> done
Stop (v0.4, C4): if (breakout start -> pullback extreme) >= shallow_pb_stop_ratio
x pullback size, the stop goes 1 tick beyond the pullback extreme instead of
the signal bar.
Resets: close below EMA20, new 20-bar low, pullback deeper than 61.8%,
breakout older than max_bars_after_breakout, or a new high (back to LEG).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "S1_H2L2"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p["s1_h2l2"]
    k, lb = q["breakout_min_bars"], q["breakout_extreme_lookback"]
    H, L, O, C = (f[c].to_numpy() for c in ("high", "low", "open", "close"))
    E, A = f["ema"].to_numpy(), f["atr"].to_numpy()
    strong, sig = f["strong_bull"].to_numpy(), f["bull_signal"].to_numpy()
    reg, htf = f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    prior_hi = pd.Series(H).shift(k).rolling(lb, min_periods=lb).max().to_numpy()   # 20-bar high before breakout bars
    prior_lo20 = pd.Series(L).shift(1).rolling(lb, min_periods=lb).min().to_numpy()
    t = tick(p)
    out: list[Setup] = []
    state, bo_i, bo_low, leg_high, pb_low = None, -1, np.nan, np.nan, np.nan

    for i in range(len(f)):
        if np.isnan(A[i]):
            continue
        # --- new breakout? (can restart state)
        if i >= k and strong[i - k + 1 : i + 1].all():
            move = C[i] - O[i - k + 1]
            if move >= q["breakout_min_move_atr"] * A[i] and not np.isnan(prior_hi[i]) and C[i] > prior_hi[i]:
                state, bo_i = "LEG", i
                bo_low = L[i - k + 1 : i + 1].min()
                leg_high, pb_low = H[i], np.nan
                continue
        if state is None:
            continue
        # --- resets
        if C[i] < E[i] or (not np.isnan(prior_lo20[i]) and L[i] < prior_lo20[i]) or i - bo_i > q["max_bars_after_breakout"]:
            state = None
            continue
        if H[i] > leg_high:  # new leg high: still in the breakout leg
            leg_high, state, pb_low = H[i], "LEG", np.nan
            continue
        pb_low = L[i] if np.isnan(pb_low) else min(pb_low, L[i])
        if (leg_high - pb_low) > q["max_pullback_frac"] * (leg_high - bo_low):
            state = None
            continue
        up, down = H[i] > H[i - 1], H[i] < H[i - 1]
        if state == "LEG":
            if down:
                state = "PB1"
        elif state == "PB1":
            if up:
                state = "BOUNCE"
        elif state == "BOUNCE":
            if down:
                state = "PB2"
        if state == "PB2":
            ctx_ok = (reg[i] != "range") if q.get("allow_unclear") else (reg[i] == "trend")
            if sig[i] and ctx_ok and htf[i] > 0:
                entry, stop = H[i] + t, L[i] - t
                pb_size = leg_high - pb_low
                c4 = q.get("shallow_pb_stop_ratio")
                if c4 is not None and pb_size > 0 and (pb_low - bo_low) >= c4 * pb_size:
                    stop = min(stop, pb_low - t)   # C4: shallow pullback -> stop beyond pullback extreme
                out.append(Setup(
                    setup=NAME, direction=1, signal_idx=i, signal_ts=f.index[i],
                    entry=entry, stop=stop, atr=float(A[i]), regime=str(reg[i]), htf_bias=float(htf[i]),
                    mm_target=float(pb_low + (leg_high - bo_low)),
                    info={"breakout_idx": int(bo_i), "leg_extreme_px": float(leg_high),
                          "bo_start_px": float(bo_low), "pullback_extreme_px": float(pb_low)},
                ))
            if up:
                state = None  # H2 bar done; one H2 per breakout
    return out


def detect(df: pd.DataFrame, p: dict, with_levels: bool = False) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels)
