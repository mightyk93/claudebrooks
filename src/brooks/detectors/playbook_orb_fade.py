"""ORB_FADE: user playbook ORB fade v0.11 (failed-breakout fade of the 09:30-10:00 range), port of the paper advisor.

Rules as ported (params block `orb_fade`, = branch claude/rules-v0.12 params `orb_atr`, v0.11):
ATR       Mean true range of the prior atr_sessions (14) completed RTH sessions.
Range     High/low of the 5m RTH bars 09:30-09:55 (range_start_et-range_end_et), all bars needed.
Arm       From the 10:00 bar on, a side arms when a 5m bar trades >= min_sweep_atr (0.06) x ATR beyond the range edge
          (above the high -> short side, below the low -> long side). The push extreme (highest high / lowest low since
          the side armed, incl. the reclaim bar) is tracked.
Signal    The first 5m bar, closing by last_signal_close_et (13:00), whose CLOSE is strictly inside the range while a
          side is armed (the arming bar itself counts). Both sides armed = ambiguous, skipped. Any reclaim resets both
          sides (a side re-arms only after a new push).
Entry     Limit at entry_body_frac (65%) of the reclaim bar's body measured from its close toward the broken edge,
          rounded to the tick (Setup order = limit). Cancelled after entry_cancel_bars (3 = 15 min).
Stop      stop_buffer_atr (0.02) x ATR beyond the push extreme, distance rounded out to the tick. Skip if the stop is
          closer than stop_min_atr (0.05) or wider than stop_max_atr (0.30) x ATR, or if 1 MNQ risks > risk_usd ($175).
Target    target_r (1.5) x stop from the fill; no breakeven. Time stop 15:50 (original flat 15:49).
Closed bars only: everything for bar i uses rows <= i.

Sources: branch claude/rules-v0.12 src/brooks/paper/orb.py (plan_today, levels) and params `orb_atr`;
         strategies/playbook_shared/15_orb_fade_v09.py, 16_orb_fade_refine.py (V11 = V10 + range end 10:00).
Deviations: the engine fills the limit on a touch (original: price must trade 1 tick through); the original also
cancels the limit if the target trades first (not modelled); a reclaim while a previous order/position is working is
emitted here and dropped by the engine's one-position rule (same effect). "1 win and done", 2-loss / -$240 day lock and
1 MNQ fixed size are replaced by the engine's global day limits and MFFU sizing; FOMC 13:30/13:57 rule replaced by the
news blackout. The global filter window (filters.window_end_et 11:30) drops reclaims closing after 11:30 unless widened.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.detectors.playbook_orb15_fixed import daily_atr, frame, hm
from brooks.features.core import build_features

NAME = "ORB_FADE"
BLOCK = "orb_fade"


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    tick, pv = p["instrument"]["tick_size"], p["instrument"]["point_value"]
    f = build_features(df, p, with_levels=False)
    mins, cal = frame(f)
    atr = daily_atr(f, mins, cal, int(q["atr_sessions"]))
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    r0, r1, last = hm(q["range_start_et"]), hm(q["range_end_et"]), hm(q["last_signal_close_et"])
    rth = (mins >= 570) & (mins < 960)
    idx = np.arange(len(f))
    qt = lambda x: round(x / tick) * tick
    out_t = lambda x: float(np.ceil(round(x / tick, 9)) * tick)
    out: list[Setup] = []
    for d in pd.unique(cal[rth]):
        a = atr.get(d, np.nan)
        if not np.isfinite(a):
            continue
        day = idx[rth & (cal == d)]
        rng = day[(mins[day] >= r0) & (mins[day] < r1)]
        if len(rng) != (r1 - r0) // 5:
            continue
        orh, orl = H[rng].max(), L[rng].min()
        sweep = q["min_sweep_atr"] * a - 1e-9
        armed = {1: False, -1: False}               # 1 = pushed above the range (-> short)
        ext = {1: -np.inf, -1: np.inf}
        for i in day[mins[day] >= r1]:
            if mins[i] + 5 > last:
                break
            if H[i] - orh >= sweep:
                armed[1] = True
            if orl - L[i] >= sweep:
                armed[-1] = True
            if armed[1]:
                ext[1] = max(ext[1], H[i])
            if armed[-1]:
                ext[-1] = min(ext[-1], L[i])
            if not (orl < C[i] < orh) or not (armed[1] or armed[-1]):
                continue
            both, up = armed[1] and armed[-1], armed[1]
            sweep_ext = ext[1] if up else ext[-1]
            armed, ext = {1: False, -1: False}, {1: -np.inf, -1: np.inf}
            if both:
                continue
            side = -1 if up else 1
            ent = qt(C[i] - side * q["entry_body_frac"] * abs(O[i] - C[i]))
            sd = out_t((sweep_ext - side * q["stop_buffer_atr"] * a - ent) * -side)
            if sd < q["stop_min_atr"] * a or sd > q["stop_max_atr"] * a or sd * pv > q["risk_usd"]:
                continue
            out.append(Setup(NAME, side, int(i), f.index[i], float(ent), float(ent - side * sd), float(A[i]),
                             str(reg[i]), float(htf[i]),
                             info={"order": "limit", "or_high_px": float(orh), "or_low_px": float(orl),
                                   "sweep_ext_px": float(sweep_ext), "daily_atr": float(a)}))
    return out
