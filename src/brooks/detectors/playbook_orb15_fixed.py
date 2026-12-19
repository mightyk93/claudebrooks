"""ORB15_FIXED: user playbook 15-minute opening-range breakout, fixed points (port of the v1/v2 research scripts).

Rules as ported (all numbers from params block `orb15_fixed`):
Range     09:30-09:45 ET high/low of the three 5m RTH bars (all three needed). Skip the day if the range is wider
          than max_range_pts (65).
Signal    Option A: the first FRESH 5m close beyond the range (close > range high and the previous bar's close
          <= range high; mirror for shorts) on bars closing signal_start_et-signal_end_et (09:50-11:00). Each side
          is checked independently and only its first cross counts (a day can give one long and one short).
ISM       (skip_ism_10am) no entry on signals closing 10:00 / 10:05 on rule-based ISM days (1st and 3rd US business
          day of the month, Jan 1 excluded) - same approximation as the original script. The first cross still
          "uses up" that side.
Entry     Market at the next bar's open (Setup order = market, entry = signal close).
Stop      Fixed stop_pts (20) from the signal close ("fixed" variant: stop = S only).
Target    target_r x stop (2R = 40 pts) from the fill; time stop time_stop_et (15:50 = original flat 15:49).
Closed bars only: every value for bar i uses rows <= i (range complete at 09:45; ISM is a calendar rule).

Sources: strategies/playbook_shared/11_playbook_backtest.py (day_signals, option A, 'fixed'),
         strategies/playbook_shared/12_playbook_v2_management.py (BE at +T/2, 15-min kill), strategies/playbook_orb_15m/README.md.
Deviations (engine cannot do them exactly):
- v2 management "BE at +20 pts (+1R) + kill after 3 completed 5m bars without a new favourable extreme" is approximated
  by the engine's time breakeven be_after_min (15 min ~ the 3-bar kill). The price breakeven at +1R exists only in the
  engine's 'scale' variant (half off at 1R + BE stop), not as a full-size BE move.
- Fixed 3 MNQ and the playbook day rules (1 win and done, lock at 2-3 losses / -$120) are replaced by the engine's
  MFFU sizing and global daily limits. FOMC "no entry after 13:30, flat 13:58" is replaced by the engine news blackout.
- Stop is measured from the signal close, the engine measures R from the actual fill (gap of 1 tick + open gap).
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.features.core import build_features

NAME = "ORB15_FIXED"
BLOCK = "orb15_fixed"
ET = "America/New_York"


def hm(s: str) -> int:
    t = pd.Timestamp(s)
    return t.hour * 60 + t.minute


def frame(df: pd.DataFrame):
    et = df.index.tz_convert(ET)
    return np.asarray(et.hour * 60 + et.minute), np.asarray(et.date)


def daily_atr(df: pd.DataFrame, mins, cal, n: int) -> pd.Series:
    """Mean true range of the prior n completed RTH sessions (09:30-16:00 ET); today's bars never used."""
    rth = (mins >= 570) & (mins < 960)
    g = df[rth].groupby(cal[rth]).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    pc = g.c.shift()
    tr = np.maximum(g.h - g.l, np.maximum((g.h - pc).abs(), (g.l - pc).abs()))
    return tr.rolling(n).mean().shift(1)


def is_ism_day(d: dt.date) -> bool:
    """Rule-based ISM approximation from 11_playbook_backtest.ism_days: 1st and 3rd business day (Jan 1 excluded)."""
    first = pd.Timestamp(d.year, d.month, 1)
    bd = pd.bdate_range(first, first + pd.offsets.MonthEnd(0))
    bd = bd[~((bd.month == 1) & (bd.day == 1))]
    return len(bd) >= 3 and d in (bd[0].date(), bd[2].date())


def orb15_detect(df: pd.DataFrame, p: dict, q: dict, name: str, stop_pts_fn) -> list[Setup]:
    """Shared ORB15 option-A core. stop_pts_fn(day_date) -> (max_range_pts, stop_pts) or None to skip the day."""
    f = build_features(df, p, with_levels=False)
    mins, cal = frame(f)
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    r0, r1 = hm(q["range_start_et"]), hm(q["range_end_et"])
    s0, s1 = hm(q["signal_start_et"]), hm(q["signal_end_et"])
    ism_closes = {hm(x) for x in q.get("ism_skip_closes_et", [])}
    rth = (mins >= 570) & (mins < 960)
    idx = np.arange(len(f))
    out: list[Setup] = []
    for d in pd.unique(cal[rth]):
        day = idx[rth & (cal == d)]
        rng = day[(mins[day] >= r0) & (mins[day] < r1)]
        if len(rng) != (r1 - r0) // 5:
            continue
        lv = stop_pts_fn(d)
        if lv is None:
            continue
        max_rng, S = lv
        hi, lo = H[rng].max(), L[rng].min()
        if hi - lo > max_rng:
            continue
        ism = q.get("skip_ism_10am", False) and is_ism_day(d)
        for side in (1, -1):
            for k in range(1, len(day)):
                i, ip = day[k], day[k - 1]
                cm = mins[i] + 5
                if not (s0 <= cm <= s1):
                    continue
                cross = (C[i] > hi and C[ip] <= hi) if side > 0 else (C[i] < lo and C[ip] >= lo)
                if not cross:
                    continue
                if not (ism and cm in ism_closes):
                    out.append(Setup(name, side, int(i), f.index[i], float(C[i]), float(C[i] - side * S),
                                     float(A[i]), str(reg[i]), float(htf[i]),
                                     info={"order": "market", "or_high_px": float(hi), "or_low_px": float(lo),
                                           "stop_pts": float(S)}))
                break                      # first breakout per side only
    return sorted(out, key=lambda s: (s.signal_idx, s.direction))


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    return orb15_detect(df, p, q, NAME, lambda d: (q["max_range_pts"], q["stop_pts"]))
