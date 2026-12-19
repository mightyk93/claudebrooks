"""MIDDAY_BOX: user playbook midday box breakout (rules v0.12 paper setup), port of the paper advisor.

Rules as ported (params block `midday_box`, = branch claude/rules-v0.12 params `midday_box`):
ATR       Mean true range of the prior atr_sessions (14) completed RTH sessions.
Box       High/low of the 5m bars 11:00-11:55 (= 1m bars 11:00-11:59, closed by 12:00). Valid only if the width is
          <= max_box_atr (0.20) x ATR.
Signal    The first 5m bar from trigger_start_et (12:00) whose CLOSE is outside the box (above -> long, below -> short),
          closing by last_trigger_close_et (15:00). The first close outside decides the day (one setup a day, even if
          it is then skipped); none by the cutoff = no trade.
Entry     Market at the next bar's open (Setup order = market, entry = trigger close).
Stop      stop_ticks_beyond_box (1) tick beyond the FAR side of the box (box low floored / high ceiled to the tick).
          Skip if 1 MNQ at that stop (estimated from the trigger close) risks more than risk_usd ($175).
Target    target_r (1.5) x stop from the fill. Time stop 15:50 (original flat 15:49).
Closed bars only: the box is complete at 12:00; everything for bar i uses rows <= i.

Sources: branch claude/rules-v0.12 src/brooks/paper/midday.py (plan_midday, levels) and params `midday_box`;
         strategies/playbook_shared/17_midday_consolidation.py (run with w=0.20, loc none, stop box, tgt k=1.5, sig_end 900).
Deviations: the $175 skip uses the trigger close instead of the actual next-bar fill; FOMC "no entry after 13:30,
flat 13:57" replaced by the engine news blackout; 1 MNQ fixed size replaced by MFFU sizing. The global filter window
(filters.window_end_et 11:30) rejects every midday signal unless it is widened to >= 15:00 for this strategy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.detectors.playbook_orb15_fixed import daily_atr, frame, hm
from brooks.features.core import build_features

NAME = "MIDDAY_BOX"
BLOCK = "midday_box"


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    tick, pv = p["instrument"]["tick_size"], p["instrument"]["point_value"]
    f = build_features(df, p, with_levels=False)
    mins, cal = frame(f)
    atr = daily_atr(f, mins, cal, int(q["atr_sessions"]))
    H, L, C = (f[c].to_numpy() for c in ("high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    b0, b1 = hm(q["box_start_et"]), hm(q["box_end_et"])
    t0, last = hm(q["trigger_start_et"]), hm(q["last_trigger_close_et"])
    n = q["stop_ticks_beyond_box"] * tick
    rth = (mins >= 570) & (mins < 960)
    idx = np.arange(len(f))
    out: list[Setup] = []
    for d in pd.unique(cal[rth]):
        a = atr.get(d, np.nan)
        if not np.isfinite(a):
            continue
        day = idx[rth & (cal == d)]
        box = day[(mins[day] >= b0) & (mins[day] < b1)]
        if len(box) != (b1 - b0) // 5:
            continue
        bh, bl = H[box].max(), L[box].min()
        if bh - bl > q["max_box_atr"] * a + 1e-9:
            continue
        for i in day[mins[day] >= t0]:
            if mins[i] + 5 > last:
                break
            side = 1 if C[i] > bh else -1 if C[i] < bl else 0
            if not side:
                continue
            stop = (np.floor(round(bl / tick, 9)) * tick - n) if side > 0 else (np.ceil(round(bh / tick, 9)) * tick + n)
            sd = (C[i] - stop) * side
            if sd > 0 and sd * pv <= q["risk_usd"]:
                out.append(Setup(NAME, side, int(i), f.index[i], float(C[i]), float(stop), float(A[i]),
                                 str(reg[i]), float(htf[i]),
                                 info={"order": "market", "box_high_px": float(bh), "box_low_px": float(bl),
                                       "daily_atr": float(a)}))
            break                              # the first close outside the box decides the day
    return out
