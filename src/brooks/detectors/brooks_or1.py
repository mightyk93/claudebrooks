"""OR1_OPEN_REV — Opening reversal at a key level (long logic, mirrored for shorts). Ported from rules v0.12.

Source: branch claude/rules-v0.12, src/brooks/detectors/opening_range.py (_detect_or1) + rules/params.yaml block
or1_open_reversal. Entry logic is a verbatim port; thresholds come from params block `or1_open_reversal`.

1. RTH only. Since the RTH open, price has fallen >= min_drop_atr x ATR (day open - day low so far).
2. The day's low so far tests a key low (prior RTH low, Globex / Asia / London low): within level_tol_atr x ATR.
3. A bull signal bar (rulebook §2) within max_bars_after_test bars of the test low, closing above level - tol
   (nearest tested level).
4. Signal bar closes by last_signal_et. Entry 1 tick above the signal bar (stop order); stop 1 tick below
   min(signal low, test low). One setup per side per day.
Closed bars only: day open / low so far and session levels use rows <= i.

DEVIATION: none in entry logic. Old setup name was OR1_OPEN_REVERSAL. v0.12 result (README) at 1.5R; target_r 1.5.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "OR1_OPEN_REV"
BLOCK = "or1_open_reversal"
KEY_LOWS = ("prior_rth_low", "globex_low", "asia_low", "london_low")


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    O, H, L, C, A = (f[c].to_numpy() for c in ("open", "high", "low", "close", "atr"))
    sig, reg, htf = f["bull_signal"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    rth = (f["session"] == "rth").to_numpy()
    close_t = (f["et"] + pd.Timedelta(minutes=5)).dt.time.to_numpy()
    td = f["trading_date"].to_numpy()
    names = [c for c in KEY_LOWS if c in f.columns]
    lv = np.column_stack([f[c].to_numpy() for c in names])
    last = pd.Timestamp(q["last_signal_et"]).time()
    t = tick(p)
    out: list[Setup] = []
    day, d_open, d_low, d_low_i, done = None, np.nan, np.inf, -1, False
    for i in range(len(f)):
        if not rth[i] or np.isnan(A[i]):
            continue
        if td[i] != day:
            day, d_open, d_low, d_low_i, done = td[i], O[i], np.inf, -1, False
        if L[i] < d_low:
            d_low, d_low_i = L[i], i
        if done or close_t[i] > last:
            continue
        a = A[i]
        if d_open - d_low < q["min_drop_atr"] * a or i - d_low_i > q["max_bars_after_test"]:
            continue
        tol = q["level_tol_atr"] * a
        row = lv[i]
        hits = [(names[k], row[k]) for k in range(len(names)) if not np.isnan(row[k]) and abs(d_low - row[k]) <= tol]
        if not hits or not sig[i]:
            continue
        name, level = min(hits, key=lambda x: abs(d_low - x[1]))
        if C[i] <= level - tol:
            continue
        out.append(Setup(setup=NAME, direction=1, signal_idx=i, signal_ts=f.index[i], entry=H[i] + t,
                         stop=min(L[i], d_low) - t, atr=float(a), regime=str(reg[i]), htf_bias=float(htf[i]),
                         info={"level": name, "level_px": float(level), "test_low_px": float(d_low),
                               "day_open_px": float(d_open)}))
        done = True
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=True)
