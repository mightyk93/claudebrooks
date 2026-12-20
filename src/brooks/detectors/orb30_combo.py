"""ORB30_COMBO: ORB30 breakout + failed-breakout fade on the same 09:30-10:00 range (v0.17 CANDIDATE, user request 2026-12-20).

Range     09:30-10:00 ET high (DHH) / low (DLL), all six 5m bars needed.
Width     (range_atr_min/max) trade the day only if (DHH-DLL) / daily ATR(atr_sessions prior RTH sessions) is inside
          [min, max]; null = no filter.
Breakout  (bo_on) ORB30 rules: first 5m close beyond the range on bars closing 10:05..signal_end_et, 15m SMA(sma_len)
          trend filter, stop at the range midpoint, stop order at the signal close, target bo_target_r, time BE
          after be_after_min (block). Skip if 1 MNQ risks > max_risk_usd_1mnq.
Fade      (fade_mode) after the FIRST close beyond the range (any direction, no SMA filter) the breakout "fails" when a
          later bar closing by fade_end_et closes back inside the range (fade_mode "reclaim") or beyond the range
          midpoint on the other side ("mid"). Enter against the breakout at the next bar's open (market), stop
          fade_stop_ticks beyond the breakout extreme (highest high / lowest low since the breakout bar), target
          fade_target_r from the fill. One fade a day. Skip if 1 MNQ risks > max_risk_usd_1mnq. If the breakout
          trade is still open the engine's one-position rule drops the fade (single-position trader).
Closed bars only: everything for bar i uses rows <= i.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.detectors.playbook_orb15_fixed import daily_atr
from brooks.features.core import build_features

NAME = "ORB30_COMBO"
BLOCK = "orb30_combo"
ET = "America/New_York"


def _hm(s: str) -> int:
    t = pd.Timestamp(s)
    return t.hour * 60 + t.minute


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    f = build_features(df, p, with_levels=False)
    et = f.index.tz_convert(ET)
    mins = np.asarray(et.hour * 60 + et.minute)
    tdate = np.asarray((et + pd.Timedelta(hours=6)).date)
    cal = np.asarray(et.date)
    r0, r1 = _hm(q["range_start_et"]), _hm(q["range_end_et"])
    s1, fe = _hm(q["signal_end_et"]), _hm(q["fade_end_et"])
    rth = (mins >= 570) & (mins < 960)
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    tick, pv = p["instrument"]["tick_size"], p["instrument"]["point_value"]
    comm, slip = p["costs"]["commission_rt"], p["sizing"]["slippage_pts"]
    cap = q["max_risk_usd_1mnq"]
    datr = daily_atr(f, mins, cal, int(q.get("atr_sessions", 14))) if (q.get("range_atr_min") is not None or q.get("range_atr_max") is not None) else None

    r = f[rth]
    b15 = pd.DataFrame({"o": r["open"].resample("15min").first(), "c": r["close"].resample("15min").last()}).dropna()
    sma = ((b15.o + b15.c) / 2).rolling(q["sma_len"]).mean().to_numpy()
    ends = (b15.index + pd.Timedelta(minutes=15)).asi8
    k = np.searchsorted(ends, (f.index + pd.Timedelta(minutes=5)).asi8, side="right") - 1
    sma_at = np.full(len(f), np.nan)
    sma_at[k >= 0] = sma[k[k >= 0]]

    def mk(i, d, entry, stop, leg, extra):
        info = {"leg": leg, **extra}
        return Setup(NAME, d, int(i), f.index[i], float(entry), float(stop), float(A[i]), str(reg[i]), float(htf[i]), info=info)

    out: list[Setup] = []
    idx = np.arange(len(f))
    for d in pd.unique(tdate[rth]):
        day = idx[rth & (tdate == d)]
        rng = day[(mins[day] >= r0) & (mins[day] < r1)]
        if len(rng) != (r1 - r0) // 5:
            continue
        hi, lo = H[rng].max(), L[rng].min()
        mid = (hi + lo) / 2
        if datr is not None:
            a = datr.get(cal[rng[0]], np.nan)
            w = (hi - lo) / a if np.isfinite(a) and a > 0 else np.nan
            if not np.isfinite(w) or (q.get("range_atr_min") is not None and w < q["range_atr_min"]) \
                    or (q.get("range_atr_max") is not None and w > q["range_atr_max"]):
                continue
        lv = {"dhh_px": float(hi), "dll_px": float(lo)}
        bo_dir, ext, faded = 0, None, False
        last = max(s1, fe if q.get("fade_mode") else 0)
        for i in day[mins[day] >= r1]:
            if mins[i] + 5 > last:
                break
            if bo_dir == 0:
                dirn = 1 if C[i] > hi else -1 if C[i] < lo else 0
                if not dirn:
                    continue
                bo_dir, ext = dirn, (H[i] if dirn == 1 else L[i])
                if q.get("bo_on", True) and mins[i] + 5 <= s1 and \
                        (not q.get("trend_filter_sma", True) or (not np.isnan(sma_at[i]) and dirn * (C[i] - sma_at[i]) > 0)):
                    risk = abs(C[i] - mid)
                    if risk > 0 and (risk + slip) * pv + comm <= cap:
                        out.append(mk(i, dirn, C[i], mid, "breakout", {**lv, "target_r": q["bo_target_r"]}))
                continue
            ext = max(ext, H[i]) if bo_dir == 1 else min(ext, L[i])
            if faded or not q.get("fade_mode") or mins[i] + 5 > fe:
                continue
            fail = (C[i] < hi if bo_dir == 1 else C[i] > lo) if q["fade_mode"] == "reclaim" else \
                   (C[i] < mid if bo_dir == 1 else C[i] > mid)
            if not fail:
                continue
            faded = True
            side = -bo_dir
            stop = ext + bo_dir * q["fade_stop_ticks"] * tick
            risk = abs(C[i] - stop)
            if risk > 0 and (risk + slip) * pv + comm <= cap:
                out.append(mk(i, side, C[i], stop, "fade",
                              {**lv, "order": "market", "target_r": q["fade_target_r"], "be_after_min": q.get("fade_be_after_min")}))
    return out
