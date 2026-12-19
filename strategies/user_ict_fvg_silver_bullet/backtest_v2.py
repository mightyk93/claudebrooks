"""ICT Silver Bullet NY v2 (user spec 2026-12-19). IN-SAMPLE / VALIDATION ONLY - holdout is locked.

Changes from v1 (backtest.py), as specified by the user:
Windows  AM only (user, 2026-12-19: PM window removed): sweep, MSS, FVG and fill all inside 09:30-11:30 ET
         (no grace, no late fills). First v2 run also had 13:05-15:00 (PM_ON, kept as a comparison row).
Entry    Limit 8 pts below the long MSS level / 8 pts above the short MSS level (the swing the MSS bar closed
         beyond). Still needs the v1 FVG (>= 4 pts, in discount/premium) to arm the setup.
Stop     As v1: 2 pts beyond the sweep extreme (FVG far edge if 1 MNQ > $200). Skip if it is not beyond entry.
Manage   Target 2R. No breakeven, no chop exit.
         SL move (once): after the fill, (a) a new MSS in the trade's direction (5m close beyond the last confirmed
         3-candle swing, body >= 1.5x avg body(20), candle in trade direction) and (b) the first new FVG in the
         trade's direction formed after the fill, followed by the first 5m close beyond it (long: above its top).
         When both are true, the stop moves to 2 pts below that FVG's bottom (long) / above its top (short),
         even if that loosens the stop (user rule: no tighten-only filter).
Time     AM fills exit at 11:30, PM fills at 15:00 (variant: 15:30), at market (1 tick slip).
Kept     Sizing min(3, floor($200 / stop $)); 15-min cancel; day max 2 trades, stop after a win, 2 losses or
         -$400; news blackout; costs $1.20 RT, 1 tick through for limit fills, 1 tick slip on stops/market.
Closed bars only: 5m signals act from the next 1m bar.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from backtest import PV, TICK, ET, COMM, prep, swings, mins, done, report  # noqa: E402
from brooks.data.loader import load_ohlcv  # noqa: E402

BASE = dict(risk=200.0, maxq=3, min_fvg=4.0, disp=1.5, pad=2.0, rr=2.0, cancel_min=15,
            max_trades=2, day_loss=400.0, through_ticks=1, slip_ticks=1, pools="pools+rth",
            entry_off=8.0, sl_pad=2.0, manage=True, am=(570, 690), pm=(0, 0), pm_exit=900, am_exit=690,
            stop_after_win=True, rr_short=None)
VAR_A = dict(max_trades=4, stop_after_win=False)   # user variant (a), 2026-12-19
VAR_B = dict(rr_short=1.0)                          # user variant (b): shorts target 1R
PM_ON = dict(pm=(785, 900), pm_exit=900)   # v2 as first run (13:05-15:00); removed 2026-12-19 by the user
COUNT = Counter()


def run(m1, m5, m15, news_ts, P):
    sh5, sl5 = swings(m5)
    H, L, O, C = m5.high.values, m5.low.values, m5.open.values, m5.close.values
    body = np.abs(C - O)
    avgb = pd.Series(body).rolling(20).mean().shift(1).values
    lastSH = pd.Series(np.where(np.r_[sh5[1:], False], H, np.nan)).shift(1).ffill().values
    lastSL = pd.Series(np.where(np.r_[sl5[1:], False], L, np.nan)).shift(1).ffill().values
    X = dict(H=H, L=L, O=O, C=C, body=body, avgb=avgb, lastSH=lastSH, lastSL=lastSL, idx=m5.index)
    sh15, sl15 = swings(m15)
    t15 = m15.index
    d5 = m5.index.date
    m1_by_day = {d: g for d, g in m1.groupby(m1.index.date)}
    news_by_day = {}
    for t in news_ts:
        news_by_day.setdefault(t.date(), []).append(t)
    trades, days = [], 0
    idx_by_day = pd.Series(np.arange(len(m5))).groupby(d5).apply(list)
    t15_day = pd.Series(np.arange(len(m15))).groupby(t15.date).apply(list)
    (a0, a1), (p0, p1) = P["am"], P["pm"]
    for d, ids in idx_by_day.items():
        rth = [i for i in ids if 570 <= mins(m5.index[i]) < 960]
        if len(rth) < 70 or d.weekday() >= 5:
            continue
        days += 1
        g1 = m1_by_day.get(d)
        nws = news_by_day.get(d, [])
        pools = []
        j15 = t15_day.get(d, [])
        for sess in ((120, 300), (420, 570)):
            js = [j for j in j15 if sess[0] <= mins(t15[j]) < sess[1]]
            if js:
                end = t15[js[-1]] + pd.Timedelta(minutes=15)
                pools += [dict(p=max(m15.high.values[j] for j in js), hi=1, at=end),
                          dict(p=min(m15.low.values[j] for j in js), hi=0, at=end)]
        for j in j15:
            mm = mins(t15[j])
            ok = (120 <= mm < 300) or (420 <= mm < 570) or (P["pools"] == "pools+rth" and 570 <= mm < 945)
            if not ok or j + 1 >= len(m15):
                continue
            at = t15[j + 1] + pd.Timedelta(minutes=15)
            if sh15[j]:
                pools.append(dict(p=m15.high.values[j], hi=1, at=at))
            if sl15[j]:
                pools.append(dict(p=m15.low.values[j], hi=0, at=at))
        amH, amL = -1e18, 1e18
        st, dirn, trades_d, wins, loss_run, pnl = 0, 0, 0, 0, 0, 0.0
        sw = rg = None
        swI = mssI = -1
        mss = mss_lvl = None
        fv = None
        busy_until = None
        for i in rth:
            t = m5.index[i]
            m = mins(t)
            tc = t + pd.Timedelta(minutes=5)
            mc = m + 5
            if m == p0:
                pools += [dict(p=amH, hi=1, at=t), dict(p=amL, hi=0, at=t)]
            if m < p0:
                amH, amL = max(amH, H[i]), min(amL, L[i])
            hit_hi = hit_lo = False
            for pl in pools:
                if pl.get("taken") or pl["at"] > t:
                    continue
                if pl["hi"] and H[i] > pl["p"]:
                    pl["taken"] = 1
                    hit_hi = True
                if not pl["hi"] and L[i] < pl["p"]:
                    pl["taken"] = 1
                    hit_lo = True
            if busy_until is not None and t < busy_until:
                continue
            busy_until = None
            win = (a0 <= m < a1) or (p0 <= m < p1)
            wend = a1 if m < a1 + 1 and m >= a0 else p1          # end of the window this bar is in
            can = trades_d < P["max_trades"] and (wins < 1 or not P["stop_after_win"]) and loss_run < 2 and pnl > -P["day_loss"]
            disp = not np.isnan(avgb[i]) and body[i] >= P["disp"] * avgb[i]
            if st == 0:
                if win and can and (hit_hi or hit_lo):
                    dirn = 1 if hit_lo else -1
                    st, sw, rg, swI, mssI, fv = 1, (L[i] if dirn > 0 else H[i]), (H[i] if dirn > 0 else L[i]), i, -1, None
                    sweep_end = wend
                continue
            if m >= sweep_end:                                  # no grace: setup dies at window end
                st = 0
                continue
            if dirn > 0:
                sw, rg = min(sw, L[i]), max(rg, H[i])
                if L[i] > H[i - 2] and L[i] - H[i - 2] >= P["min_fvg"]:
                    fv = (L[i], H[i - 2], i)
                if mssI < 0:
                    mss = lastSH[i]
            else:
                sw, rg = max(sw, H[i]), min(rg, L[i])
                if H[i] < L[i - 2] and L[i - 2] - H[i] >= P["min_fvg"]:
                    fv = (L[i - 2], H[i], i)
                if mssI < 0:
                    mss = lastSL[i]
            if mssI >= 0 and i == mssI + 1:
                st = 0
                if fv is None or mc >= sweep_end:
                    continue
                top, bot, _ = fv
                hi_r, lo_r = (rg, sw) if dirn > 0 else (sw, rg)
                eq = (hi_r + lo_r) / 2
                if (dirn > 0 and bot > eq) or (dirn < 0 and top < eq):
                    continue
                e = round((mss_lvl - dirn * P["entry_off"]) / TICK) * TICK
                sp = sw - dirn * P["pad"]
                risk = (e - sp) * dirn
                n = min(P["maxq"], int(P["risk"] // (risk * PV))) if risk > 0 else 0
                if n < 1:
                    sp = (bot if dirn > 0 else top) - dirn * P["pad"]
                    risk = (e - sp) * dirn
                    n = min(P["maxq"], int(P["risk"] // (risk * PV))) if risk > 0 else 0
                if n < 1:
                    continue
                COUNT["setups"] += 1
                tr = sim_trade(g1, X, tc, dirn, e, sp, risk, n, nws, P, sweep_end)
                if tr is None:
                    busy_until = tc + pd.Timedelta(minutes=P["cancel_min"])
                    continue
                tr.update(date=d, window="AM" if sweep_end == a1 else "PM", n=n, risk_usd=risk * n * PV)
                trades.append(tr)
                busy_until = tr["exit_t"]
                trades_d += 1
                pnl += tr["pnl"]
                wins += tr["why"] == "target"
                loss_run = loss_run + 1 if tr["pnl"] < 0 else 0
                continue
            if mssI < 0 and mss is not None and not np.isnan(mss) and disp:
                if (dirn > 0 and C[i] > mss and C[i] > O[i]) or (dirn < 0 and C[i] < mss and C[i] < O[i]):
                    mssI, mss_lvl = i, mss
            if st == 1 and i - swI > 24:
                st = 0
    return trades, days


def sim_trade(g1, X, t0, dirn, e, sp, risk, n, nws, P, wend):
    thr, slip = P["through_ticks"] * TICK, P["slip_ticks"] * TICK
    tgt = e + dirn * (P["rr_short"] if dirn < 0 and P["rr_short"] else P["rr"]) * risk
    day0 = t0.normalize()
    w_t = day0 + pd.Timedelta(minutes=wend)
    cancel_t = min(t0 + pd.Timedelta(minutes=P["cancel_min"]), w_t)
    exit_t = day0 + pd.Timedelta(minutes=P["am_exit"] if wend == P["am"][1] else P["pm_exit"])
    bars = g1[(g1.index >= t0) & (g1.index <= exit_t)]
    in_news = lambda ts: any(abs((ts - x).total_seconds()) <= 120 for x in nws)
    filled = None
    for ts, b in bars.iterrows():
        if ts >= cancel_t:
            return None
        if (dirn > 0 and b.high >= tgt) or (dirn < 0 and b.low <= tgt):
            return None
        if in_news(ts):
            continue
        if (dirn > 0 and b.low <= e - thr) or (dirn < 0 and b.high >= e + thr):
            filled = ts
            break
    if filled is None:
        return None
    H, L, O, C, body, avgb, idx = X["H"], X["L"], X["O"], X["C"], X["body"], X["avgb"], X["idx"]
    lastS = X["lastSH"] if dirn > 0 else X["lastSL"]
    fill_b5 = filled.floor("5min")
    stop, moved, mss_seen, fvg, fvg_closed = sp, False, False, None, False
    for ts, b in bars[bars.index >= filled].iterrows():
        if ts >= exit_t or any(0 <= (x - ts).total_seconds() <= 120 for x in nws):
            return done(e, b.open - dirn * slip, dirn, n, filled, ts, "time" if ts >= exit_t else "news", risk) | dict(moved=moved)
        if (dirn > 0 and b.low <= stop) or (dirn < 0 and b.high >= stop):
            return done(e, stop - dirn * slip, dirn, n, filled, ts, "moved stop" if moved else "stop", risk) | dict(moved=moved)
        if ts > filled and ((dirn > 0 and b.high >= tgt + thr) or (dirn < 0 and b.low <= tgt - thr)):
            return done(e, tgt, dirn, n, filled, ts, "target", risk) | dict(moved=moved)
        if not P["manage"] or moved or (ts.minute + 1) % 5:
            continue
        s5 = ts - pd.Timedelta(minutes=4)                       # this 1m bar closes the 5m bar starting at s5
        if s5 <= fill_b5:
            continue                                            # only 5m bars that start after the fill bar
        j = idx.get_loc(s5)
        disp = not np.isnan(avgb[j]) and body[j] >= P["disp"] * avgb[j]
        if not mss_seen and disp and not np.isnan(lastS[j]):
            mss_seen = (dirn > 0 and C[j] > lastS[j] and C[j] > O[j]) or (dirn < 0 and C[j] < lastS[j] and C[j] < O[j])
        if fvg is not None and not fvg_closed:
            fvg_closed = (dirn > 0 and C[j] > fvg[0]) or (dirn < 0 and C[j] < fvg[1])
        if fvg is None:
            if dirn > 0 and L[j] > H[j - 2] and L[j] - H[j - 2] >= P["min_fvg"]:
                fvg = (L[j], H[j - 2])
            elif dirn < 0 and H[j] < L[j - 2] and L[j - 2] - H[j] >= P["min_fvg"]:
                fvg = (L[j - 2], H[j])
        if mss_seen and fvg_closed:
            stop = fvg[1] - P["sl_pad"] if dirn > 0 else fvg[0] + P["sl_pad"]
            moved = True
    return None


if __name__ == "__main__":
    split = sys.argv[1] if len(sys.argv) > 1 else "in_sample"
    assert split in ("in_sample", "validation"), "holdout is locked"
    tag = split.replace("_", "")
    raw = load_ohlcv(f"data/{split}/mnq_1m.parquet")
    news = pd.read_csv("config/news_calendar.csv")
    news_ts = [pd.Timestamp(x).tz_convert(ET) for x in news[news.event.isin(["FOMC", "NFP", "CPI"])].ts]
    m1, m5, m15 = prep(raw)
    cfg_hash = hashlib.sha1(json.dumps(BASE, sort_keys=True).encode()).hexdigest()[:10]
    print(f"ICT Silver Bullet NY v2 - {split} {raw.index[0].date()}..{raw.index[-1].date()} - config {cfg_hash}")
    res = {}
    tr, days = run(m1, m5, m15, news_ts, BASE)
    res["base"] = report("BASE v2 (user spec)", tr, days)
    df = pd.DataFrame(tr)
    if len(df):
        print("  exits:", dict(Counter(df.why)), " SL moved in", int(df.moved.sum()), "trades")
        print("  by window:", {k: f"{len(g)} tr, {g.pnl.sum():+,.0f} $, win {(g.pnl > 0).mean():.0%}" for k, g in df.groupby("window")})
        print("  by year:", {k: f"{len(g)} tr, {g.pnl.sum():+,.0f} $" for k, g in df.groupby(pd.to_datetime(df.date).dt.year)})
        print("  by side:", {("long" if k > 0 else "short"): f"{len(g)} tr, {g.pnl.sum():+,.0f} $" for k, g in df.groupby("side")})
        print(f"  avg contracts {df.n.mean():.2f}, avg risk {df.risk_usd.mean():.0f} $")
        os.makedirs("reports", exist_ok=True)
        df.to_csv(f"reports/ict_sb_v2_{tag}_trades_{cfg_hash}.csv", index=False)
    for label, ch in [("with PM 13:05-15:00 (first v2 run)", PM_ON),
                      ("no SL move (isolates the SL rule)", dict(manage=False)),
                      ("stress: 2-tick slip", dict(slip_ticks=2)),
                      ("touch fills (optimistic)", dict(through_ticks=0))]:
        t2, d2 = run(m1, m5, m15, news_ts, dict(BASE, **ch))
        res[label] = report(label, t2, d2)
    with open(f"reports/ict_sb_v2_{tag}_{cfg_hash}.json", "w") as f:
        json.dump(dict(config=BASE, hash=cfg_hash, rule_version="user ICT SB NY v2", split=split,
                       results={k: {a: float(b) for a, b in v.items()} for k, v in res.items()}), f, indent=1, default=str)
