"""S3 — Failed breakout below a 20-bar low or key level (mirrored for highs). Rulebook §3 S3.

Break bar j: low pokes below a reference (20-bar low, or a key level the prior
bar was above) by <= max_poke_atr × ATR. Within reversal_within_bars bars a
strong bull bar closes back above the reference => signal bar.
Range context raises the score (preferred, not required).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "S3_FAILED_BO"
KEY_LOWS = ("prior_rth_low", "globex_low", "asia_low", "london_low")


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p["s3_failed_bo"]
    H, L, C = (f[c].to_numpy() for c in ("high", "low", "close"))
    A = f["atr"].to_numpy()
    strong, reg, htf = f["strong_bull"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    lo20 = pd.Series(L).shift(1).rolling(q["extreme_lookback"], min_periods=q["extreme_lookback"]).min().to_numpy()
    keys = [c for c in KEY_LOWS if c in f.columns]
    t = tick(p)
    out: list[Setup] = []
    active: list[dict] = []  # pending breaks: {ref, name, j, low}

    for i in range(len(f)):
        a = A[i]
        if np.isnan(a):
            continue
        # update/expire pending breaks, check for failure (reversal) on this bar
        still = []
        fired = False
        for b in active:
            b["low"] = min(b["low"], L[i])
            if b["ref"] - b["low"] > q["max_poke_atr"] * a or i - b["j"] > q["reversal_within_bars"]:
                continue
            if i > b["j"] and strong[i] and C[i] > b["ref"] and not fired:
                fired = True
                out.append(Setup(
                    setup=NAME, direction=1, signal_idx=i, signal_ts=f.index[i],
                    entry=H[i] + t, stop=L[i] - t, atr=float(a), regime=str(reg[i]),
                    htf_bias=float(htf[i]), score=1.0 if reg[i] == "range" else 0.0,
                    info={"ref": b["name"], "ref_px": float(b["ref"]), "break_idx": int(b["j"]),
                          "poke_low_px": float(b["low"])},
                ))
                continue
            still.append(b)
        active = still
        # new breaks on this bar (a break bar can also be the reversal bar only from i+1)
        refs = []
        if not np.isnan(lo20[i]):
            refs.append(("lo20", lo20[i]))
        for c in keys:
            v = f[c].iat[i]
            if i > 0 and not np.isnan(v) and L[i - 1] >= v:
                refs.append((c, v))
        for name, ref in refs:
            if L[i] < ref and ref - L[i] <= q["max_poke_atr"] * a and not any(b["name"] == name for b in active):
                active.append({"ref": float(ref), "name": name, "j": i, "low": float(L[i])})
    return out


def detect(df: pd.DataFrame, p: dict, with_levels: bool = True) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels)
