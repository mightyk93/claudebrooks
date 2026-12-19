"""ICT_FVG_SB: the user's ICT 5m/15m FVG Silver Bullet, v1 (ported 2026-12-19; REJECTED strategy, re-run only).

Source: strategies/user_ict_fvg_silver_bullet/backtest.py (+ README.md, "Rules (v1)"). Entry logic ported bar for bar;
exits come from the engine. All thresholds are in the params block `ict_fvg_sb`.

Pools     Per ET calendar day: high and low of the 15m bars in each pool session (02:00-05:00, 07:00-09:30 ET), usable from
          the end of the session's last 15m bar; 15m 3-candle swing highs/lows formed in those sessions and (rth_swing_pools)
          in RTH 09:30-15:45, usable from the close of the 15m bar after the pivot's confirming bar (as the source). At
          am_pool_add_et (14:00) the RTH high/low before 14:00 is added. Each pool is taken once.
Sweep     An RTH 5m bar that trades beyond an untaken pool, opening in a sweep window (09:30-11:30, 14:00-15:00) and
          before no_setup_after_et: SSL taken -> look for a long, BSL taken -> short (both -> long, as the source).
MSS       After the sweep: 5m close beyond the last confirmed 3-candle 5m swing in the other direction (level fixed at the
          MSS bar), body >= disp_mult x the average body of the previous avg_body_len bars, candle in trade direction.
          The setup dies when the bar is outside the window + grace_min (30 min) or > max_bars_after_sweep bars after the sweep.
FVG       Latest 3-bar gap >= min_fvg_pts formed after the sweep, up to the bar after the MSS bar; part of it in discount
          (long) / premium (short) of the sweep extreme -> leg extreme.
Signal    Close of the bar after the MSS bar (skip if that close is after no_setup_after_et).
Entry     Limit at the FVG proximal edge (entry: ce = FVG midpoint). Engine: info order=limit, entry_cancel_bars = 15 min.
Stop      stop_pad_pts beyond the sweep extreme; if 1 MNQ would risk > max_risk_usd_1mnq there, stop_pad_pts beyond the
          FVG far edge; skip if still larger.
Exit      target_r 2R, time_stop_et 15:50 (engine; R from the limit fill).
Busy      After a setup, no new sweep is armed during the limit's cancel window (source: busy until filled/cancelled).

Deviations from the original (engine exits / closed-bar rule):
- No BE at 1R and no "3 bars without a new extreme" chop exit (the engine has neither; the source's main exit was chop).
- Limit fills on touch (source needed 1 tick through) and are not cancelled when price hits the target first.
- Day rules are the engine's (max 2 trades, 2 losses, flat 15:55, news); no "stop after a win" or -$400 day stop. While a
  filled trade is open the detector keeps scanning; the engine skips setups during the open trade.
- The global window filter keeps signals closing 09:30-11:30 only: the PM window (77 of 313 source trades) and AM setups
  armed in the 11:30-12:00 grace are dropped.
- The source's 5m swing series used a 1-bar look-ahead (pivot flag shifted one bar early, level = the bar before the
  pivot). Ported as its docstring states: pivot k confirmed at the close of k+1, level = the pivot's high/low.
- The source skipped days with < 70 RTH bars (needs the whole day): dropped (look-ahead); the engine handles early closes.
- Sizing is the engine's (project sizing), not min(3, floor($200 / stop $)).
Closed bars only: everything for bar i uses rows <= i.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup
from brooks.features.core import build_features

NAME = "ICT_FVG_SB"
BLOCK = "ict_fvg_sb"
ET = "America/New_York"


def _hm(s: str) -> int:
    t = pd.Timestamp(s)
    return t.hour * 60 + t.minute


def _swings(h: np.ndarray, l: np.ndarray):
    """3-candle fractal at bar k (needs bar k+1). The last bar is never a pivot (not confirmed yet)."""
    sh = np.zeros(len(h), bool)
    sl = np.zeros(len(h), bool)
    if len(h) >= 3:
        sh[1:-1] = (h[1:-1] >= h[:-2]) & (h[1:-1] >= h[2:])
        sl[1:-1] = (l[1:-1] <= l[:-2]) & (l[1:-1] <= l[2:])
    return sh, sl


def scan(df: pd.DataFrame, p: dict, block: str, name: str) -> list[Setup]:
    q = p[block]
    f = build_features(df, p, with_levels=False)
    et = f.index.tz_convert(ET)
    mins = np.asarray(et.hour * 60 + et.minute)
    cdate = np.asarray(et.date)
    wday = np.asarray(et.weekday)
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    n = len(f)

    body = np.abs(C - O)
    avgb = pd.Series(body).rolling(int(q["avg_body_len"])).mean().shift(1).to_numpy()
    sh5, sl5 = _swings(H, L)
    lastSH = pd.Series(np.where(sh5, H, np.nan)).shift(1).ffill().to_numpy()   # known at the close of k+1
    lastSL = pd.Series(np.where(sl5, L, np.nan)).shift(1).ffill().to_numpy()

    # 15m bars (ET clock, left-labelled) from the 5m bars
    m15 = pd.DataFrame({"high": f["high"], "low": f["low"]}, index=et).resample("15min", label="left", closed="left") \
        .agg({"high": "max", "low": "min"}).dropna()
    t15 = m15.index
    h15, l15 = m15["high"].to_numpy(), m15["low"].to_numpy()
    sh15, sl15 = _swings(h15, l15)
    min15 = np.asarray(t15.hour * 60 + t15.minute)
    d15 = np.asarray(t15.date)
    by15: dict = {}
    for j, d in enumerate(d15):
        by15.setdefault(d, []).append(j)

    sess = [(_hm(a), _hm(b)) for a, b in q["pool_sessions_et"]]
    rth_sw = q.get("rth_swing_pools", True)
    rsw0, rsw1 = 570, _hm(q.get("rth_swing_pool_end_et", "15:45"))
    wins = [(_hm(a), _hm(b)) for a, b in q["sweep_windows_et"]]
    grace = int(q.get("grace_min", 0))
    strict = bool(q.get("strict_window", False))
    last_m = _hm(q["no_setup_after_et"]) if q.get("no_setup_after_et") else 24 * 60
    am_add = _hm(q["am_pool_add_et"]) if q.get("am_pool_add_et") else None
    entry_mode = q.get("entry", "proximal")
    off = float(q.get("entry_offset_pts", 0.0))
    pad, min_fvg, dmult = float(q["stop_pad_pts"]), float(q["min_fvg_pts"]), float(q["disp_mult"])
    max_usd, max_bars = float(q["max_risk_usd_1mnq"]), int(q["max_bars_after_sweep"])
    cancel = int(q.get("entry_cancel_bars", p["orders"]["entry_cancel_bars"]))
    pv, tk = p["instrument"]["point_value"], p["instrument"]["tick_size"]

    idx = np.arange(n)
    rth = (mins >= 570) & (mins < 960) & (wday < 5)
    out: list[Setup] = []
    for d in pd.unique(cdate[rth]):
        day = idx[rth & (cdate == d)]
        pools: list[list] = []                     # [price, is_high, usable_from (ET ts), taken]
        j15 = by15.get(d, [])
        for s0, s1 in sess:
            js = [j for j in j15 if s0 <= min15[j] < s1]
            if js:
                end = t15[js[-1]] + pd.Timedelta(minutes=15)
                pools += [[max(h15[j] for j in js), 1, end, False], [min(l15[j] for j in js), 0, end, False]]
        for j in j15:
            mm = min15[j]
            ok = any(s0 <= mm < s1 for s0, s1 in sess) or (rth_sw and rsw0 <= mm < rsw1)
            if not ok or j + 1 >= len(t15):
                continue
            at = t15[j + 1] + pd.Timedelta(minutes=15)
            if sh15[j]:
                pools.append([h15[j], 1, at, False])
            if sl15[j]:
                pools.append([l15[j], 0, at, False])

        amH, amL = -1e18, 1e18
        st, dirn, sw, rg, swI, mssI, mss, mss_lvl, fv, wend = 0, 0, 0.0, 0.0, -1, -1, np.nan, np.nan, None, 0
        busy_end = -1
        for i in day:
            t, m = et[i], mins[i]
            mc = m + 5
            if am_add is not None:
                if m == am_add:
                    pools += [[amH, 1, t, False], [amL, 0, t, False]]
                if m < am_add:
                    amH, amL = max(amH, H[i]), min(amL, L[i])
            hit_hi = hit_lo = False
            for pl in pools:
                if pl[3] or pl[2] > t:
                    continue
                if pl[1] and H[i] > pl[0]:
                    pl[3] = hit_hi = True
                elif not pl[1] and L[i] < pl[0]:
                    pl[3] = hit_lo = True
            if i < busy_end:
                continue
            w = next(((a, b) for a, b in wins if a <= m < b), None)
            in_grace = any(a <= m < b + grace for a, b in wins)
            disp = not np.isnan(avgb[i]) and body[i] >= dmult * avgb[i]
            if st == 0:
                if w is not None and m < last_m and (hit_hi or hit_lo):
                    dirn = 1 if hit_lo else -1
                    st, sw, rg, swI, mssI, fv, wend = 1, (L[i] if dirn > 0 else H[i]), (H[i] if dirn > 0 else L[i]), i, -1, None, w[1]
                continue
            if strict and m >= wend:              # v2: no grace, the setup dies at the window end
                st = 0
                continue
            if dirn > 0:
                sw, rg = min(sw, L[i]), max(rg, H[i])
                if L[i] > H[i - 2] and L[i] - H[i - 2] >= min_fvg:
                    fv = (L[i], H[i - 2])
                if mssI < 0:
                    mss = lastSH[i]
            else:
                sw, rg = max(sw, H[i]), min(rg, L[i])
                if H[i] < L[i - 2] and L[i - 2] - H[i] >= min_fvg:
                    fv = (L[i - 2], H[i])
                if mssI < 0:
                    mss = lastSL[i]
            if mssI >= 0 and i == mssI + 1:
                st = 0
                if fv is None or (strict and mc >= wend) or mc > last_m:
                    continue
                top, bot = fv
                eq = (rg + sw) / 2
                if (dirn > 0 and bot > eq) or (dirn < 0 and top < eq):
                    continue
                if entry_mode == "mss_offset":
                    e = round((mss_lvl - dirn * off) / tk) * tk
                elif entry_mode == "ce":
                    e = round((top + bot) / 2 / tk) * tk
                else:
                    e = top if dirn > 0 else bot
                sp = sw - dirn * pad
                risk = (e - sp) * dirn
                if not (risk > 0 and risk * pv <= max_usd):
                    sp = (bot if dirn > 0 else top) - dirn * pad
                    risk = (e - sp) * dirn
                    if not (risk > 0 and risk * pv <= max_usd):
                        continue
                out.append(Setup(name, dirn, int(i), f.index[i], float(e), float(sp), float(A[i]), str(reg[i]),
                                 float(htf[i]), info={"order": "limit", "fvg_top": float(top), "fvg_bot": float(bot),
                                                      "mss_lvl": float(mss_lvl), "sweep": float(sw)}))
                busy_end = i + 1 + cancel
                continue
            if mssI < 0 and not np.isnan(mss) and disp:
                if (dirn > 0 and C[i] > mss and C[i] > O[i]) or (dirn < 0 and C[i] < mss and C[i] < O[i]):
                    mssI, mss_lvl = i, mss
            if st == 1 and ((not strict and not in_grace) or i - swI > max_bars):
                st = 0
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return scan(df, p, BLOCK, NAME)
