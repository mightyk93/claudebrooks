"""ORB15_ATR: user playbook 15-minute ORB rebuilt in ATR units (v0.8), port of 13_orb_atr.py (candidate row).

Rules as ported (params block `orb15_atr`):
ATR       Mean true range of the prior atr_sessions (14) completed RTH sessions (09:30-16:00 ET), known before the open.
Range     09:30-09:45 high/low (three 5m bars). Skip the day if wider than max_range_atr (0.27) x ATR.
Signal    Same as ORB15_FIXED option A: first fresh 5m close beyond the range per side on bars closing 09:50-11:00;
          ISM-day 10:00/10:05 signal closes skipped (rule-based calendar approximation).
Entry     Market at the next bar's open.
Stop      stop_atr (0.08) x ATR from the signal close. Skip the day if 1 MNQ at that stop risks more than
          max_risk_usd_1mnq ($125; original size = min(3, floor($125 / stop $)), skip if 0).
Target    target_r x stop (2R = 0.16 ATR). Time stop 15:50.
Closed bars only (ATR uses prior sessions; range complete at 09:45).

Sources: strategies/playbook_shared/13_orb_atr.py, 14_orb_atr_sizing.py, strategies/playbook_orb_15m/README.md.
Deviations: BE at +0.08 ATR (+1R) and the 15-min stale-bar kill switch are approximated by be_after_min (15) as in
ORB15_FIXED (price BE only in the engine's 'scale' variant). Variable 1-3 MNQ sizing and day locks
(2 losses / -$240, 1 win and done) are replaced by the engine's MFFU sizing and global daily limits; FOMC 13:30/13:58
rule replaced by the news blackout.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.detectors.playbook_orb15_fixed import daily_atr, frame, orb15_detect

NAME = "ORB15_ATR"
BLOCK = "orb15_atr"


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    mins, cal = frame(df)
    atr = daily_atr(df, mins, cal, int(q["atr_sessions"]))
    pv = p["instrument"]["point_value"]

    def levels(d):
        a = atr.get(d, np.nan)
        if not np.isfinite(a):
            return None
        S = q["stop_atr"] * a
        if q.get("max_risk_usd_1mnq") is not None and S * pv > q["max_risk_usd_1mnq"]:
            return None
        return q["max_range_atr"] * a, S

    return orb15_detect(df, p, q, NAME, levels)
