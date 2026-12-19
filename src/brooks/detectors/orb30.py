"""ORB30_3R: 30-minute opening-range breakout, 1:3 (CANDIDATE, rules v0.13.3; user-approved backtest 2026-12-19).

Range     09:30-10:00 ET high (DHH) and low (DLL) of the 5m RTH bars; needs all six bars.
Signal    The FIRST 5m close beyond the range on bars closing 10:05-11:30 ET. Close above DHH = long,
          below DLL = short. Only the first breakout of the day counts (no re-entry, max one setup a day).
Trend     (orb30.trend_filter_sma) long only if the signal close is above the 15m SMA(14) of (open+close)/2,
          short only below; RTH 15m bars, latest bucket completed by the signal bar's close (same as the cockpit).
Volume    (orb30.min_open_rvol, v0.13.6) trade only if the 09:30-10:00 volume is >= min_open_rvol x the average of the
          same window over the previous orb30.rvol_days RTH days (known at 10:00; skip until enough history).
Entry     Stop order at the signal close (fills at the next bar's open when it opens beyond, like a market order).
Stop      Range midpoint. Skip if 1 MNQ would risk more than orb30.max_risk_usd_1mnq incl. slippage + commission.
Target    orders.target_r (3R); time stop orders.time_stop_et; flat rules, news and costs as every strategy.
Closed bars only: everything for bar i uses rows <= i.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.features.core import build_features

NAME = "ORB30_3R"
BLOCK = "orb30"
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
    r0, r1, s1 = _hm(q["range_start_et"]), _hm(q["range_end_et"]), _hm(q["signal_end_et"])
    rth = (mins >= 570) & (mins < 960)
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()

    sma_at = np.full(len(f), np.nan)
    if q.get("trend_filter_sma", True):
        r = f[rth]
        b15 = pd.DataFrame({"o": r["open"].resample("15min").first(), "c": r["close"].resample("15min").last()}).dropna()
        sma = ((b15.o + b15.c) / 2).rolling(q["sma_len"]).mean().to_numpy()
        ends = (b15.index + pd.Timedelta(minutes=15)).asi8
        k = np.searchsorted(ends, (f.index + pd.Timedelta(minutes=5)).asi8, side="right") - 1
        ok = k >= 0
        sma_at[ok] = sma[k[ok]]

    pv, comm = p["instrument"]["point_value"], p["costs"]["commission_rt"]
    slip = p["sizing"]["slippage_pts"]
    out: list[Setup] = []
    idx = np.arange(len(f))
    V = df["volume"].to_numpy() if "volume" in df.columns else None
    rv_min, rv_n, hist = q.get("min_open_rvol"), int(q.get("rvol_days", 20)), []
    for d in pd.unique(tdate[rth]):
        day = idx[rth & (tdate == d)]
        rng = day[(mins[day] >= r0) & (mins[day] < r1)]
        if len(rng) != (r1 - r0) // 5:
            continue
        if rv_min is not None and V is not None:
            vol, prev = float(V[rng].sum()), hist[-rv_n:]
            hist.append(vol)
            if len(prev) < rv_n or vol < rv_min * (sum(prev) / len(prev)):
                continue
        hi, lo = H[rng].max(), L[rng].min()
        mid = (hi + lo) / 2
        for i in day[(mins[day] >= r1) & (mins[day] + 5 <= s1)]:
            dirn = 1 if C[i] > hi else -1 if C[i] < lo else 0
            if not dirn:
                continue
            if not q.get("trend_filter_sma", True) or (not np.isnan(sma_at[i]) and dirn * (C[i] - sma_at[i]) > 0):
                risk = abs(C[i] - mid)
                if risk > 0 and (risk + slip) * pv + comm <= q["max_risk_usd_1mnq"]:
                    out.append(Setup(NAME, dirn, int(i), f.index[i], float(C[i]), float(mid), float(A[i]),
                                     str(reg[i]), float(htf[i]), info={"dhh_px": float(hi), "dll_px": float(lo)}))
            break                      # first breakout of the day only
    return out
