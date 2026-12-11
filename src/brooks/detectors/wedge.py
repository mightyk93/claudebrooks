"""S2 — Wedge / three-push bottom (mirrored for tops). Rulebook §3 S2.

Causal ZigZag: a pivot is confirmed only once price reverses by
zigzag_atr × ATR from the extreme. Push 1 and 2 are confirmed pivot lows
(L1 > L2) with a confirmed pivot high after L2. Push 3 is the lowest low
since that pivot high, below L2, extending less than push 2 did.
A bull signal bar within max_bars_after_push3 bars of push 3 emits a setup
(entry_no 1, 2 … so the "second entry" preference can be studied).
W1 (flat EMA20 over w1_flat_ema_bars, < w1_flat_ema_atr x ATR): the signal bar
must be a full-bodied bull bar after a bar has broken its prior bar's high.
W3: skip if >= w3_min_full_bodies of the w3_lookback bars ending at push 3 are
full-bodied bear bars AND push 3 is > w3_ema_dist_atr x ATR below EMA20.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "S2_WEDGE"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p["s2_wedge"]
    H, L, C, O = (f[c].to_numpy() for c in ("high", "low", "close", "open"))
    A, E = f["atr"].to_numpy(), f["ema"].to_numpy()
    body = f["body_ratio"].to_numpy()
    fb = q.get("full_body_ratio") or 1.01
    full_bull = (C > O) & (body >= fb)
    full_bear = (C < O) & (body >= fb)
    w1 = q.get("w1_flat_ema_bars") is not None
    w3 = q.get("w3_min_full_bodies") is not None
    broke_since: dict[int, bool] = {}
    sig, reg, htf = f["bull_signal"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    lvl_cols = [c for c in ("prior_rth_low", "globex_low", "asia_low", "london_low") if c in f.columns]
    t = tick(p)
    out: list[Setup] = []
    pivots: list[tuple[str, int, float]] = []  # (kind, bar idx, price), confirmed
    zz_dir, ext, ext_i = 0, np.nan, -1
    entries: dict[int, int] = {}

    for i in range(len(f)):
        a = A[i]
        if np.isnan(a):
            continue
        thr = q["zigzag_atr"] * a
        # --- causal zigzag update
        if zz_dir == 0:
            zz_dir, ext, ext_i = (1, H[i], i)
        elif zz_dir == 1:
            if H[i] > ext:
                ext, ext_i = H[i], i
            elif ext - L[i] >= thr:
                pivots.append(("H", ext_i, ext))
                zz_dir, ext, ext_i = -1, L[i], i
        else:
            if L[i] < ext:
                ext, ext_i = L[i], i
            elif H[i] - ext >= thr:
                pivots.append(("L", ext_i, ext))
                zz_dir, ext, ext_i = 1, H[i], i
        # --- wedge check: need ... L1, H, L2, H(last confirmed pivot is a high)
        last_h = next((j for j in range(len(pivots) - 1, -1, -1) if pivots[j][0] == "H"), None)
        if last_h is None or last_h < 3:
            continue
        seq = pivots[last_h - 3 : last_h + 1]
        if [s[0] for s in seq] != ["L", "H", "L", "H"]:
            continue
        (_, i1, l1), (_, _, h1), (_, i2, l2), (_, ih2, h2) = seq
        seg = L[ih2 + 1 : i + 1]
        if len(seg) == 0:
            continue
        p3_i = ih2 + 1 + int(np.argmin(seg))
        l3 = L[p3_i]
        if not (l2 < l1 and l3 < l2 and (l2 - l3) < (l1 - l2)):
            continue
        if i - p3_i > q["max_bars_after_push3"] or H[i] >= h2:
            continue
        # W3: momentum into push 3 (many full-bodied bars down, push 3 far below EMA20) -> skip
        if w3:
            lb = q["w3_lookback"]
            n_full = int(full_bear[max(0, p3_i - lb + 1): p3_i + 1].sum())
            if n_full >= q["w3_min_full_bodies"] and (E[p3_i] - l3) > q["w3_ema_dist_atr"] * A[p3_i]:
                continue
        # W1: flat EMA20 -> need a break of the prior bar's high after push 3, then a full-bodied bull close
        if w1 and i >= q["w1_flat_ema_bars"] and abs(E[i] - E[i - q["w1_flat_ema_bars"]]) < q["w1_flat_ema_atr"] * a:
            if i > p3_i and H[i] > H[i - 1]:
                broke_since[p3_i] = True
            if not (broke_since.get(p3_i) and full_bull[i]):
                continue
            ok = True
        else:
            ok = bool(sig[i])
        if ok:
            n = entries.get(p3_i, 0) + 1
            entries[p3_i] = n
            near_lvl = any(abs(l3 - f[c].iat[i]) <= 0.5 * a for c in lvl_cols if not np.isnan(f[c].iat[i]))
            out.append(Setup(
                setup=NAME, direction=1, signal_idx=i, signal_ts=f.index[i],
                entry=H[i] + t, stop=min(L[i], l3) - t, atr=float(a), regime=str(reg[i]),
                htf_bias=float(htf[i]), mm_target=float(h2), score=1.0 if near_lvl else 0.0,
                info={"entry_no": n, "push1_px": float(l1), "push2_px": float(l2), "push3_px": float(l3),
                      "push3_idx": int(p3_i), "near_key_level": bool(near_lvl)},
            ))
    return out


def detect(df: pd.DataFrame, p: dict, with_levels: bool = True) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels)
