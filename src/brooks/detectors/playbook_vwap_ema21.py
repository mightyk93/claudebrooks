"""VWAP_EMA21: user playbook VWAP + 21 EMA trend pullback ('15/30 fixed' variant), port of 11_playbook_backtest.py.

Rules as ported (params block `vwap_ema21`):
Bias      At the signal close, the last COMPLETED 15m bar (all-session 15m closes): long if its close is above the session
          VWAP at that 15m close and the 15m EMA(ema15_len=21) is rising (ema[k] > ema[k-ema15_slope_bars], 2);
          short mirror (close below VWAP and EMA falling). VWAP = RTH session VWAP of the typical price from 09:30.
Signal    5m bar closing signal_start_et-signal_end_et (10:00-14:00) that dips into the zone [EMA21_5m, VWAP]:
          low <= zone top, low >= zone bottom - zone_tolerance_pts (5), close > zone top, bull candle (close > open);
          short mirror. Every qualifying bar is a setup (the engine keeps one position at a time).
ISM       (skip_ism_10am) no signals closing 10:00 / 10:05 on rule-based ISM days (1st and 3rd business day).
Entry     Market at the next bar's open.
Stop      Fixed stop_pts (15) from the signal close ('fixed' variant).
Target    target_r x stop (2R = 30 pts) from the fill. Time stop 15:50 (original flat 15:49).
Closed bars only: 15m buckets are used only once complete (end <= signal close); EMAs and VWAP are causal.

Sources: strategies/playbook_shared/11_playbook_backtest.py (day_signals 'vwap', variant 15/30 fixed),
         12_playbook_v2_management.py, strategies/playbook_vwap_ema21_pullback/README.md.
Deviations: VWAP is built from 5m bars (original: 1m typical price x volume), so it differs slightly intrabar.
v1 day rules (3 MNQ, 1 win and done, 2 losses) and the FOMC 13:30/13:58 rule are replaced by MFFU sizing, global
day limits and the news blackout. v2 management (probe/add, BE, kill) is not ported (README: it did not make the
setup positive). The global filter window (filters.window_end_et 11:30) drops signals after 11:30 unless widened.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.detectors.playbook_orb15_fixed import frame, hm, is_ism_day
from brooks.features.core import build_features

NAME = "VWAP_EMA21"
BLOCK = "vwap_ema21"


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    q = p[BLOCK]
    f = build_features(df, p, with_levels=False)
    mins, cal = frame(f)
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    E = f["close"].ewm(span=q["ema5_len"], adjust=False).mean().to_numpy()
    # session VWAP (RTH, from 09:30), value at each 5m close
    rth = (mins >= 570) & (mins < 960)
    vol = f["volume"].to_numpy() if "volume" in f.columns else np.ones(len(f))
    tp = (H + L + C) / 3
    V = np.full(len(f), np.nan)
    sess = pd.Series(np.where(rth, cal, None), index=f.index)
    pv_c = pd.Series(np.where(rth, tp * vol, 0.0)).groupby(sess.values).cumsum().to_numpy()
    v_c = pd.Series(np.where(rth, vol, 0.0)).groupby(sess.values).cumsum().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        V[rth] = (pv_c / np.where(v_c > 0, v_c, np.nan))[rth]
    # 15m bars (all sessions): close = last 5m close of the bucket; EMA over completed 15m closes
    c15 = f["close"].resample("15min", label="left", closed="left").last().dropna()
    e15 = c15.ewm(span=q["ema15_len"], adjust=False).mean().to_numpy()
    end15 = (c15.index + pd.Timedelta(minutes=15)).asi8
    close_ts = (f.index + pd.Timedelta(minutes=5)).asi8
    pos_by_close = {t: i for i, t in enumerate(close_ts)}
    sb = int(q["ema15_slope_bars"])
    s0, s1 = hm(q["signal_start_et"]), hm(q["signal_end_et"])
    ism_closes = {hm(x) for x in q.get("ism_skip_closes_et", [])}
    tol, S = q["zone_tolerance_pts"], q["stop_pts"]
    out: list[Setup] = []
    ism_cache: dict = {}
    for i in np.flatnonzero(rth):
        cm = mins[i] + 5
        if not (s0 <= cm <= s1) or np.isnan(V[i]):
            continue
        d = cal[i]
        if q.get("skip_ism_10am", False) and cm in ism_closes:
            if d not in ism_cache:
                ism_cache[d] = is_ism_day(d)
            if ism_cache[d]:
                continue
        k = int(np.searchsorted(end15, close_ts[i], side="right")) - 1
        if k < sb:
            continue
        j = pos_by_close.get(end15[k])
        if j is None or not rth[j] or cal[j] != d or np.isnan(V[j]):
            continue
        cl15, v15 = c15.iloc[k], V[j]
        top, bot = max(E[i], V[i]), min(E[i], V[i])
        side = 0
        if cl15 > v15 and e15[k] > e15[k - sb] and bot - tol <= L[i] <= top and C[i] > top and C[i] > O[i]:
            side = 1
        elif cl15 < v15 and e15[k] < e15[k - sb] and bot <= H[i] <= top + tol and C[i] < bot and C[i] < O[i]:
            side = -1
        if side:
            out.append(Setup(NAME, side, int(i), f.index[i], float(C[i]), float(C[i] - side * S), float(A[i]),
                             str(reg[i]), float(htf[i]),
                             info={"order": "market", "vwap_px": float(V[i]), "ema21_px": float(E[i])}))
    return out
