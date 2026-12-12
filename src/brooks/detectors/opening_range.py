"""Opening-range setups (first hour of RTH). Long logic, mirrored for shorts.

OR1 — Opening reversal at a key level [B idea, G thresholds]
  1. Since the RTH open, price has fallen >= or1.min_drop_atr x ATR (open - low so far).
  2. The day's low so far tests a key low (prior RTH low, Globex/Asia/London low):
     within or1.level_tol_atr x ATR of it, above or below.
  3. A bull signal bar (rulebook §2) within or1.max_bars_after_test bars of the test low,
     whose close is back above the level - tol.
  4. Signal bar closes by or1.last_signal_et. Entry 1 tick above the signal bar;
     stop 1 tick below the lower of signal bar low and the test low. One per side per day.

OR2 — Breakout pullback after the opening range [B idea, G thresholds]
  1. Opening range = high/low of RTH bars opening before or2.or_end_et (default 10:00).
  2. Breakout: a strong bull bar (rulebook §2) closes above the OR high, by or2.last_breakout_et.
  3. Pullback: at least one later bar makes a lower high. Pullback must hold:
     no close below the OR midpoint (else the setup is cancelled).
  4. Signal: bull signal bar during the pullback whose low is within
     or2.max_pb_below_or_atr x ATR below the OR high (or above it).
     Entry 1 tick above; stop 1 tick below the lower of signal bar low and pullback low.
     One per side per day; window/stop-width filters apply as for all setups.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

OR1, OR2 = "OR1_OPEN_REVERSAL", "OR2_BO_PULLBACK"
KEY_LOWS = ("prior_rth_low", "globex_low", "asia_low", "london_low")


def _hm(s: str):
    return pd.Timestamp(s).time()


def _detect_or1(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p["or1_open_reversal"]
    H, L, C, A = (f[c].to_numpy() for c in ("high", "low", "close", "atr"))
    sig, reg, htf = f["bull_signal"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    rth = (f["session"] == "rth").to_numpy()
    close_t = (f["et"] + pd.Timedelta(minutes=5)).dt.time.to_numpy()
    td = f["trading_date"].to_numpy()
    lv = np.column_stack([f[c].to_numpy() for c in KEY_LOWS if c in f.columns])
    names = [c for c in KEY_LOWS if c in f.columns]
    last = _hm(q["last_signal_et"])
    t = tick(p)
    out: list[Setup] = []
    day, d_open, d_low, d_low_i, done = None, np.nan, np.inf, -1, False
    for i in range(len(f)):
        if not rth[i] or np.isnan(A[i]):
            continue
        if td[i] != day:
            day, d_open, d_low, d_low_i, done = td[i], f["open"].iat[i], np.inf, -1, False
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
        out.append(Setup(setup=OR1, direction=1, signal_idx=i, signal_ts=f.index[i], entry=H[i] + t,
                         stop=min(L[i], d_low) - t, atr=float(a), regime=str(reg[i]), htf_bias=float(htf[i]),
                         info={"level": name, "level_px": float(level), "test_low_px": float(d_low),
                               "day_open_px": float(d_open)}))
        done = True
    return out


def _detect_or2(f: pd.DataFrame, p: dict) -> list[Setup]:
    q = p["or2_bo_pullback"]
    H, L, C, A = (f[c].to_numpy() for c in ("high", "low", "close", "atr"))
    strong, sig = f["strong_bull"].to_numpy(), f["bull_signal"].to_numpy()
    reg, htf = f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    rth = (f["session"] == "rth").to_numpy()
    open_t = f["et"].dt.time.to_numpy()
    close_t = (f["et"] + pd.Timedelta(minutes=5)).dt.time.to_numpy()
    td = f["trading_date"].to_numpy()
    or_end, last_bo = _hm(q["or_end_et"]), _hm(q["last_breakout_et"])
    t = tick(p)
    out: list[Setup] = []
    day = None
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
        if C[i] < mid:            # pullback failed: cancel for the day
            done = True
            continue
        if state == "BO":
            if H[i] < H[i - 1]:
                state, pb_low = "PB", L[i]
            else:
                continue
        pb_low = min(pb_low, L[i])
        if sig[i] and L[i] >= or_hi - q["max_pb_below_or_atr"] * A[i]:
            out.append(Setup(setup=OR2, direction=1, signal_idx=i, signal_ts=f.index[i], entry=H[i] + t,
                             stop=min(L[i], pb_low) - t, atr=float(A[i]), regime=str(reg[i]), htf_bias=float(htf[i]),
                             info={"or_high_px": float(or_hi), "or_low_px": float(or_lo), "pullback_low_px": float(pb_low)}))
            done = True
    return out


def detect_or1(df: pd.DataFrame, p: dict, with_levels: bool = True) -> list[Setup]:
    return run_both_sides(df, p, _detect_or1, with_levels)


def detect_or2(df: pd.DataFrame, p: dict, with_levels: bool = True) -> list[Setup]:
    return run_both_sides(df, p, _detect_or2, with_levels)
