"""S3_FAILED_BO — Failed breakout below a 20-bar low or key low (mirrored for highs). Ported from rules v0.12.

Source: branch claude/rules-v0.12, src/brooks/detectors/failed_breakout.py + rules/params.yaml block s3_failed_bo.
Entry logic is a verbatim port; thresholds come from params block `s3_failed_bo`.

Break     bar j's low pokes below a reference by <= max_poke_atr x ATR. References: the prior
          extreme_lookback-bar low, and key lows (prior RTH / Globex / Asia / London low) that the prior bar was
          at or above. One pending break per reference.
Fail      within reversal_within_bars bars (from bar j+1), a strong bull bar closes back above the reference
          -> signal bar. The break is dropped if the poke extends beyond max_poke_atr x ATR.
Entry     1 tick above the signal bar (stop order); stop 1 tick below it. At most one setup per bar.
Score     1.0 in range context (preferred, not required); not used by the engine.
Closed bars only: trailing windows; session levels are known at bar i (checked by the feature look-ahead test).

DEVIATION: none in entry logic. v0.12 never fixed a target for S3 (README lists 1R / 1.5R / 2R / 3R);
this block uses target_r 3.0 = the v0.12 orders default. Exits are the v0.13+ engine's.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "S3_FAILED_BO"
BLOCK = "s3_failed_bo"
KEY_LOWS = ("prior_rth_low", "globex_low", "asia_low", "london_low")


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    H, L, C = (f[c].to_numpy() for c in ("high", "low", "close"))
    A = f["atr"].to_numpy()
    strong, reg, htf = f["strong_bull"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    lb = q["extreme_lookback"]
    lo20 = pd.Series(L).shift(1).rolling(lb, min_periods=lb).min().to_numpy()
    keys = [c for c in KEY_LOWS if c in f.columns]
    KV = {c: f[c].to_numpy() for c in keys}
    t = tick(p)
    out: list[Setup] = []
    active: list[dict] = []

    for i in range(len(f)):
        a = A[i]
        if np.isnan(a):
            continue
        still, fired = [], False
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
        refs = []
        if not np.isnan(lo20[i]):
            refs.append(("lo20", lo20[i]))
        for c in keys:
            v = KV[c][i]
            if i > 0 and not np.isnan(v) and L[i - 1] >= v:
                refs.append((c, v))
        for name, ref in refs:
            if L[i] < ref and ref - L[i] <= q["max_poke_atr"] * a and not any(b["name"] == name for b in active):
                active.append({"ref": float(ref), "name": name, "j": i, "low": float(L[i])})
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=True)
