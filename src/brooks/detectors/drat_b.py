"""DRAT_B: TRAMA quick reversal + TRAMA200 trend filter (Drat PDF "Quick Reversal Wins", p.15). PORT; failed validation.

Sources  strategies/drat_b_trama_quick_reversal/README.md, strategies/drat_trama_shared/08_trama_feasibility.py (`setup_b`),
         09_trama_filter_ob_liquidity.py (`setup_b_filtered`, mode "above"), 10_b200_validation.py (validation run).
         Cockpit History: k:'drat_b' (in-sample +$6/day -> validation -$21/day at flat 10 MNQ).

Rules as ported (long; shorts = exact mirror via run_both_sides; TRAMA is mirror-symmetric)
  TRAMA20 / TRAMA50 / TRAMA200 (lengths drat_b.trama_fast / trama_target / trama_trend) on 5m closes, causal.
  Setup    the previous drat_b.below_bars closes were all below TRAMA20, and the signal bar closes above it.
  Room     TRAMA50 - close in [drat_b.gap_min_pts, drat_b.gap_max_pts] points.
  Trend    (drat_b.trend_filter) close > TRAMA200 (the validated "B + TRAMA200" version).
  Window   signal bar OPEN time in [drat_b.start_et, drat_b.end_et) ET (original 09:35-15:00).
  Entry    market at the next bar's open (entry = signal close; R measured from the fill).
  Stop     lowest low of the last drat_b.stop_lookback bars (incl. the signal bar) - drat_b.stop_ticks ticks.
Closed bars only: everything for bar i uses rows <= i.

Deviations from the original
  * Exit: original TP = TRAMA50 at the signal (a price) plus a 12-bar time exit. The engine exits at
    drat_b.target_r x R (fixed mode); the TRAMA50 price is mm_target (scale mode) and info["tgt_px"].
    The engine has no bars-held exit: the 12-bar time exit is NOT modelled (only the clock time stop 15:50).
  * Original market fills had no slippage; the engine adds 1 tick. Original skipped if TRAMA50 <= fill (rare).
  * Original sizing: flat 10 MNQ (and 10/2 MNQ by stop <= 15 pts in 10_); the engine uses project sizing.
  * The global entry window (filters.window_*_et, 09:30-11:30) still applies in the engine.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick
from brooks.detectors.drat_a import bar_minutes, hm, trama

NAME = "DRAT_B"
BLOCK = "drat_b"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q, tk = p[BLOCK], tick(p)
    L, C = f["low"].to_numpy(float), f["close"].to_numpy(float)
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    mins = bar_minutes(f)
    t20, t50 = trama(C, int(q["trama_fast"])), trama(C, int(q["trama_target"]))
    nb = int(q["below_bars"])
    run = pd.Series((C < t20).astype(int)).shift(1).rolling(nb).sum().to_numpy() == nb
    gap = t50 - C
    ok = run & (C > t20) & (gap >= q["gap_min_pts"]) & (gap <= q["gap_max_pts"]) \
        & (mins >= hm(q["start_et"])) & (mins < hm(q["end_et"]))
    if q.get("trend_filter", True):
        ok &= C > trama(C, int(q["trama_trend"]))
    lowk = pd.Series(L).rolling(int(q["stop_lookback"])).min().to_numpy()
    out: list[Setup] = []
    for i in np.where(ok)[0]:
        if np.isnan(lowk[i]):
            continue
        stop = lowk[i] - q["stop_ticks"] * tk
        out.append(Setup(NAME, 1, int(i), f.index[i], float(C[i]), float(stop), float(A[i]), str(reg[i]),
                         float(htf[i]), mm_target=float(t50[i]),
                         info={"order": "market", "tgt_px": float(t50[i]),
                               "rr_orig": float((t50[i] - C[i]) / (C[i] - stop))}))
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=False)
