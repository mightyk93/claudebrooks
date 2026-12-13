"""ICT 5m/15m FVG Silver Bullet & NY AM (user strategy v1, cockpit). IN-SAMPLE ONLY (2021-2024).

Rules fixed before the run, same logic as tradingview/ict_fvg_silver_bullet.pine and the cockpit indicator:
Pools    15m 3-candle swing highs/lows formed 02:00-05:00 and 07:00-09:30 ET, plus those sessions' high/low.
         Variant "pools+rth" also adds confirmed 15m swings formed during RTH (the cockpit's behaviour).
         At 14:00 the 09:30-14:00 high and low are added. A pool counts once confirmed (next 15m close).
Windows  Sweep must happen 09:30-11:30 or 14:00-15:00 ET; MSS/FVG may complete up to 30 min later.
Sweep    5m bar trades beyond an untaken pool (BSL above -> look for shorts, SSL below -> longs).
MSS      5m close beyond the last confirmed 3-candle 5m swing in the other direction, body >= 1.5 x avg body(20).
FVG      3-bar gap >= 4 pts formed after the sweep, up to one bar after the MSS bar (latest one wins).
         Part of the FVG must be in discount (longs) / premium (shorts) of sweep extreme -> leg extreme.
Entry    Limit at the FVG proximal edge, placed at the close of the bar after the MSS. Cancel after 15 min,
         if price reaches the target first, or at 15:30. No setups after 15:30.
Stop     2 pts beyond the sweep extreme; if 1 MNQ would risk > $200 there, 2 pts beyond the FVG far edge.
Size     min(3, floor($200 / stop $)); skip if 0.
Manage   Target 2R; stop to breakeven after 1R; exit at market after 3 closed 5m bars without a new
         favourable extreme; flat 15:50.
Day      Max 2 trades; stop after a target hit or 2 losses in a row or day <= -$400.
News     No fills from 2 min before to 2 min after FOMC/NFP/CPI; open trades exit 2 min before (MFFU rule).
Costs    $1.20 RT per contract; limit fills need a trade 1 tick through the price; 1 tick slip on stop and
         market exits. Stress row: 2 ticks.
Closed bars only: signals use completed 5m/15m bars; fills are simulated on later 1m bars.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

from brooks.data.loader import load_ohlcv

ET, PV, TICK, COMM = "America/New_York", 2.0, 0.25, 1.20
BASE = dict(risk=200.0, maxq=3, min_fvg=4.0, disp=1.5, pad=2.0, rr=2.0, cancel_min=15, chop=3,
            max_trades=2, day_loss=400.0, through_ticks=1, slip_ticks=1, pools="pools+rth", entry="proximal")


def prep(raw: pd.DataFrame):
    et = raw.index.tz_convert(ET)
    m1 = raw.copy()
    m1.index = et
    agg = dict(open="first", high="max", low="min", close="last")
    m5 = m1.resample("5min", label="left", closed="left").agg(agg).dropna()
    m15 = m1.resample("15min", label="left", closed="left").agg(agg).dropna()
    return m1, m5, m15


def swings(df: pd.DataFrame):
    """3-candle fractal at bar k, known at the close of bar k+1."""
    h, l = df.high.values, df.low.values
    sh = np.zeros(len(df), bool)
    sl = np.zeros(len(df), bool)
    sh[1:-1] = (h[1:-1] >= h[:-2]) & (h[1:-1] >= h[2:])
    sl[1:-1] = (l[1:-1] <= l[:-2]) & (l[1:-1] <= l[2:])
    return sh, sl


def mins(ts) -> int:
    return ts.hour * 60 + ts.minute


def run(m1, m5, m15, news_ts, P):
    sh5, sl5 = swings(m5)
    H, L, O, C = m5.high.values, m5.low.values, m5.open.values, m5.close.values
    body = np.abs(C - O)
    avgb = pd.Series(body).rolling(20).mean().shift(1).values
    # last confirmed 5m swing known at the close of bar i (pivot at i-1)
    lastSH = pd.Series(np.where(np.r_[sh5[1:], False], H, np.nan)).shift(1).ffill().values
    lastSL = pd.Series(np.where(np.r_[sl5[1:], False], L, np.nan)).shift(1).ffill().values
    sh15, sl15 = swings(m15)
    t15 = m15.index
    d5 = m5.index.date
    m1_by_day = {d: g for d, g in m1.groupby(m1.index.date)}
    news_by_day = {}
    for t in news_ts:
        news_by_day.setdefault(t.date(), []).append(t)
    trades = []
    days = 0
    idx_by_day = pd.Series(np.arange(len(m5))).groupby(d5).apply(list)
    t15_day = pd.Series(np.arange(len(m15))).groupby(t15.date).apply(list)
    for d, ids in idx_by_day.items():
        rth = [i for i in ids if 570 <= mins(m5.index[i]) < 960]
        if len(rth) < 70 or d.weekday() >= 5:
            continue
        days += 1
        g1 = m1_by_day.get(d)
        nws = news_by_day.get(d, [])
        # ---- pools
        pools = []
        j15 = t15_day.get(d, [])
        for sess in ((120, 300), (420, 570)):
            js = [j for j in j15 if sess[0] <= mins(t15[j]) < sess[1]]
            if js:
                hi = max(m15.high.values[j] for j in js)
                lo = min(m15.low.values[j] for j in js)
                end = t15[js[-1]] + pd.Timedelta(minutes=15)
                pools += [dict(p=hi, hi=1, at=end), dict(p=lo, hi=0, at=end)]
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
        mss = None
        fv = None
        busy_until = None
        for i in rth:
            t = m5.index[i]
            m = mins(t)
            tc = t + pd.Timedelta(minutes=5)
            if m == 840:
                pools += [dict(p=amH, hi=1, at=t), dict(p=amL, hi=0, at=t)]
            if m < 840:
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
                continue                                   # a limit or trade from an earlier setup is live
            busy_until = None
            win = (570 <= m < 690) or (840 <= m < 900)
            grace = (570 <= m < 720) or (840 <= m < 930)
            can = trades_d < P["max_trades"] and wins < 1 and loss_run < 2 and pnl > -P["day_loss"] and m < 930
            disp = not np.isnan(avgb[i]) and body[i] >= P["disp"] * avgb[i]
            if st == 0:
                if win and can and (hit_hi or hit_lo):
                    dirn = 1 if hit_lo else -1
                    st, sw, rg, swI, mssI, fv = 1, (L[i] if dirn > 0 else H[i]), (H[i] if dirn > 0 else L[i]), i, -1, None
                continue
            # st == 1: wait for MSS, then FVG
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
                if fv is None:
                    continue
                top, bot, _ = fv
                hi_r, lo_r = (rg, sw) if dirn > 0 else (sw, rg)
                eq = (hi_r + lo_r) / 2
                if (dirn > 0 and bot > eq) or (dirn < 0 and top < eq) or tc.hour * 60 + tc.minute > 930:
                    continue
                e = top if dirn > 0 else bot
                if P["entry"] == "ce":
                    e = round((top + bot) / 2 / TICK) * TICK
                sp = sw - dirn * P["pad"]
                risk = abs(e - sp)
                n = min(P["maxq"], int(P["risk"] // (risk * PV))) if risk > 0 else 0
                if n < 1:
                    sp = (bot if dirn > 0 else top) - dirn * P["pad"]
                    risk = abs(e - sp)
                    n = min(P["maxq"], int(P["risk"] // (risk * PV))) if risk > 0 else 0
                if n < 1:
                    continue
                tr = sim_trade(g1, m5, i, tc, dirn, e, sp, risk, n, nws, P)
                if tr is None:
                    busy_until = tc + pd.Timedelta(minutes=P["cancel_min"])
                    continue
                tr.update(date=d, window="AM" if m < 720 else "PM", n=n, risk_usd=risk * n * PV)
                trades.append(tr)
                busy_until = tr["exit_t"]
                trades_d += 1
                pnl += tr["pnl"]
                wins += tr["why"] == "target"
                loss_run = loss_run + 1 if tr["pnl"] < 0 else 0
                continue
            if mssI < 0 and mss is not None and not np.isnan(mss) and disp:
                if (dirn > 0 and C[i] > mss and C[i] > O[i]) or (dirn < 0 and C[i] < mss and C[i] < O[i]):
                    mssI = i
            if st == 1 and (not grace or i - swI > 24):
                st = 0
    return trades, days


def sim_trade(g1, m5, i, t0, dirn, e, sp, risk, n, nws, P):
    """Limit placed at t0 (close of setup bar). Walk 1m bars. Returns trade dict or None if never filled."""
    thr = P["through_ticks"] * TICK
    slip = P["slip_ticks"] * TICK
    tgt = e + dirn * P["rr"] * risk
    be = e + dirn * risk
    cancel_t = min(t0 + pd.Timedelta(minutes=P["cancel_min"]), t0.normalize() + pd.Timedelta(hours=15, minutes=30))
    flat_t = t0.normalize() + pd.Timedelta(hours=15, minutes=50)
    bars = g1[(g1.index >= t0) & (g1.index < flat_t + pd.Timedelta(minutes=1))]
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
    stop, be_done, ext, stale = sp, False, e, 0
    post = bars[bars.index >= filled]
    last5 = None
    for ts, b in post.iterrows():
        if ts >= flat_t or any(0 <= (x - ts).total_seconds() <= 120 for x in nws):
            px = b.open - dirn * slip
            return done(e, px, dirn, n, filled, ts, "flat" if ts >= flat_t else "news", risk)
        if (dirn > 0 and b.low <= stop) or (dirn < 0 and b.high >= stop):
            return done(e, stop - dirn * slip, dirn, n, filled, ts, "breakeven" if be_done else "stop", risk)
        if ts > filled and ((dirn > 0 and b.high >= tgt + thr) or (dirn < 0 and b.low <= tgt - thr)):
            return done(e, tgt, dirn, n, filled, ts, "target", risk)
        if not be_done and ((dirn > 0 and b.high >= be) or (dirn < 0 and b.low <= be)):
            be_done, stop = True, e
        # chop check at each 5m close
        if (ts.minute + 1) % 5 == 0:
            b5 = m5.loc[ts - pd.Timedelta(minutes=4)] if (ts - pd.Timedelta(minutes=4)) in m5.index else None
            if b5 is not None and ts - pd.Timedelta(minutes=4) > filled - pd.Timedelta(minutes=filled.minute % 5):   # bars after the fill bar
                fav = (dirn > 0 and b5.high > ext) or (dirn < 0 and b5.low < ext)
                if fav:
                    ext, stale = (b5.high if dirn > 0 else b5.low), 0
                else:
                    stale += 1
                if stale >= P["chop"]:
                    return done(e, b5.close - dirn * slip, dirn, n, filled, ts + pd.Timedelta(minutes=1), "chop", risk)
    return None


def done(e, x, dirn, n, t_in, t_out, why, risk):
    pnl = (x - e) * dirn * n * PV - COMM * n
    return dict(entry=e, exit=x, side=dirn, entry_t=t_in, exit_t=t_out, why=why, pnl=pnl, R=pnl / (risk * n * PV))


def report(name, tr, days):
    if not tr:
        print(f"{name}: no trades in {days} days")
        return {}
    df = pd.DataFrame(tr)
    eq = df.pnl.cumsum()
    dd = (eq - eq.cummax()).min()
    gw, gl = df.pnl[df.pnl > 0].sum(), -df.pnl[df.pnl < 0].sum()
    out = dict(trades=len(df), days=days, per_day=len(df) / days, win=(df.pnl > 0).mean(), avg_usd=df.pnl.mean(),
               total=df.pnl.sum(), pf=gw / gl if gl else np.inf, avgR=df.R.mean(), maxdd=dd)
    print(f"{name}: {len(df)} trades / {days} days ({out['per_day']:.2f}/day)  win {out['win']:.0%}  "
          f"avg {out['avg_usd']:+.1f} $/trade  {out['avgR']:+.2f}R  total {out['total']:+,.0f} $  PF {out['pf']:.2f}  maxDD {dd:,.0f} $")
    return out


if __name__ == "__main__":
    split = sys.argv[1] if len(sys.argv) > 1 else "in_sample"
    assert split in ("in_sample", "validation"), "holdout is locked"
    tag = split.replace("_", "")
    raw = load_ohlcv(f"data/{split}/mnq_1m.parquet")
    news = pd.read_csv("config/news_calendar.csv")
    news = news[news.event.isin(["FOMC", "NFP", "CPI"])]
    news_ts = [pd.Timestamp(x).tz_convert(ET) for x in news.ts]
    m1, m5, m15 = prep(raw)
    cfg_hash = hashlib.sha1(json.dumps(BASE, sort_keys=True).encode()).hexdigest()[:10]
    print(f"ICT FVG Silver Bullet v1 - {split} {raw.index[0].date()}..{raw.index[-1].date()} - config {cfg_hash}")
    res = {}
    tr, days = run(m1, m5, m15, news_ts, BASE)
    res["base"] = report("BASE (rules as written, cockpit pools)", tr, days)
    df = pd.DataFrame(tr)
    if len(df):
        print("  exits:", dict(Counter(df.why)))
        print("  by window:", {k: f"{len(g)} tr, {g.pnl.sum():+,.0f} $, win {(g.pnl > 0).mean():.0%}" for k, g in df.groupby("window")})
        print("  by year:", {k: f"{len(g)} tr, {g.pnl.sum():+,.0f} $" for k, g in df.groupby(pd.to_datetime(df.date).dt.year)})
        print("  by side:", {("long" if k > 0 else "short"): f"{len(g)} tr, {g.pnl.sum():+,.0f} $" for k, g in df.groupby("side")})
        print(f"  avg contracts {df.n.mean():.2f}, avg risk {df.risk_usd.mean():.0f} $")
        os.makedirs("reports", exist_ok=True)
        df.to_csv(f"reports/ict_fvg_sb_{tag}_trades_{cfg_hash}.csv", index=False)
    for label, ch in [("stress: 2-tick slip", dict(slip_ticks=2)),
                      ("touch fills (optimistic)", dict(through_ticks=0)),
                      ("pools: London/pre-market only", dict(pools="sessions")),
                      ("entry at 50% CE", dict(entry="ce")),
                      ("FVG min 6 pts", dict(min_fvg=6.0)),
                      ("displacement 1.2x", dict(disp=1.2))]:
        P = dict(BASE, **ch)
        t2, d2 = run(m1, m5, m15, news_ts, P)
        res[label] = report(label, t2, d2)
    with open(f"reports/ict_fvg_sb_{tag}_{cfg_hash}.json", "w") as f:
        json.dump(dict(config=BASE, hash=cfg_hash, rule_version="user ICT v1", split=split,
                       results={k: {a: float(b) for a, b in v.items()} for k, v in res.items()}), f, indent=1)
