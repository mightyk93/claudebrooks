"""ORB failed-breakout fade (user rules for v0.9, 2026-12-15). IN-SAMPLE by default; rules fixed before the run.

Range   High/low of the 5m bars 09:30-10:05 (range set at 10:10 ET).
Signal  From the 10:10 bar on: a 5m bar trades above the range high (or below the low); the first 5m bar that then
        CLOSES back inside the range (same bar counts) is the reclaim bar. Fade it: above -> SHORT, below -> LONG.
        Reclaim bars must close by 13:00 ET. One order/position at a time; a side re-arms only after a new cross.
Entry   Limit at 65% of the reclaim bar's body, measured from its close back toward the broken edge:
        short = close + 0.65*|open-close|, long = close - 0.65*|open-close|. Fill needs a trade 1 tick through.
        Cancel if unfilled after 15 min (3 bars) or if price reaches the target first.   [cancel rule: my default]
R       1R = 0.1 x ATR(14) (mean true range of the prior 14 RTH sessions).
Exits   Stop 1.5R from entry, target 4R, at +2R move the stop to +0.5R. No other exit (no kill switch).
Size    min(3, floor($risk / (stop pts x $2))); skip if 0.
Day     Rule 5 unchanged: one win and done; stop after 2 losses or day <= -$240; flat 15:49 (FOMC 13:57).
News    No fills T-2..T+2 min around FOMC/NFP/CPI; open trades exit at T-2 (MFFU).
Costs   $1.20 RT per micro; 1 tick slip on stop/market exits.
Usage   python strategies/playbook_shared/15_orb_fade_v09.py [in_sample|validation] [risk_usd]
"""
import hashlib, json, os, sys
import numpy as np
import pandas as pd
from brooks.data.loader import load_ohlcv

ET, PV, TICK, COST = "America/New_York", 2.0, 0.25, 1.20
BASE = dict(range_end=610, sig_end=780, body_frac=0.65, r_atr=0.10, stop_r=1.5, tgt_r=4.0, be_at_r=2.0, be_to_r=0.5,
            cancel_min=15, risk=175.0, maxq=3, max_range_atr=None, min_range_atr=None, min_sweep_atr=0.0,
            max_bars_since_cross=None, skip_news_days=False, day_lock=-240.0, slip_ticks=1)


def daily_atr(rth):
    g = rth.groupby(rth.index.date).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    tr = np.maximum(g.h - g.l, np.maximum((g.h - g.c.shift()).abs(), (g.l - g.c.shift()).abs()))
    return tr.rolling(14).mean().shift(1)


def prep(raw):
    et = raw.tz_convert(ET); m = et.index.hour * 60 + et.index.minute
    rth = et[(m >= 570) & (m < 960)]
    return rth, daily_atr(rth)


def news_times():
    n = pd.read_csv("config/news_calendar.csv")
    n = n[n.event.str.startswith(("FOMC", "NFP", "CPI"))]
    ts = [pd.Timestamp(x).tz_convert(ET) for x in n.ts]
    fomc = {t.date() for t, e in zip(ts, n.event) if e.startswith("FOMC")}
    return ts, fomc


def run(rth, atr, P, news, fomc):
    trades = []; byday = {}
    for t in news: byday.setdefault(t.date(), []).append(t)
    for d, day in rth.groupby(rth.index.date):
        a = atr.get(d, np.nan)
        if not np.isfinite(a) or len(day) < 300: continue
        nws = byday.get(d, [])
        if P["skip_news_days"] and nws: continue
        mins = (day.index.hour * 60 + day.index.minute).to_numpy()
        o, h, l, c = (day[k].to_numpy() for k in ("open", "high", "low", "close"))
        rng = mins < P["range_end"]
        orH, orL = h[rng].max(), l[rng].min(); width = orH - orL
        if P["max_range_atr"] and width > P["max_range_atr"] * a: continue
        if P["min_range_atr"] and width < P["min_range_atr"] * a: continue
        R = P["r_atr"] * a; sd, td = P["stop_r"] * R, P["tgt_r"] * R
        q = int(min(P["maxq"], np.floor(P["risk"] / (sd * PV))))
        if q < 1: continue
        flat = 837 if d in fomc else 949
        blk = lambda i: any(abs((day.index[i] - x).total_seconds()) <= 120 for x in nws)
        pre = lambda i: any(0 <= (x - day.index[i]).total_seconds() <= 120 for x in nws)
        b5 = day.resample("5min", label="left", closed="left").agg(open=("open", "first"), high=("high", "max"),
                                                                     low=("low", "min"), close=("close", "last")).dropna()
        b5m = b5.index.hour * 60 + b5.index.minute
        armed = {1: None, -1: None}           # side -> index of 5m bar of first cross; 1 = crossed above (short)
        wins = losses = 0; pnl = 0.0; busy_until = -1
        for j in range(len(b5)):
            bm = b5m[j]
            if bm < P["range_end"]: continue
            close_m = bm + 5
            if close_m > P["sig_end"]: break
            if wins >= 1 or losses >= 2 or pnl <= P["day_lock"]: break
            hi, lo, cl, op = b5.high.iat[j], b5.low.iat[j], b5.close.iat[j], b5.open.iat[j]
            if hi > orH + P["min_sweep_atr"] * a and armed[1] is None: armed[1] = j
            if lo < orL - P["min_sweep_atr"] * a and armed[-1] is None: armed[-1] = j
            inside = orL < cl < orH
            sig = None
            for side in (1, -1):
                if armed[side] is not None and inside:
                    if P["max_bars_since_cross"] is not None and j - armed[side] > P["max_bars_since_cross"]:
                        armed[side] = None; continue
                    sig = side if sig is None else 0
            if not sig: continue
            for side in (1, -1):
                if armed[side] is not None: armed[side] = None
            if close_m <= busy_until: continue
            dirn = -sig                        # crossed above -> short
            body = abs(op - cl)
            ent = cl - dirn * P["body_frac"] * body
            ent = round(ent / TICK) * TICK
            stop, tgt = ent - dirn * sd, ent + dirn * td
            i0 = int(np.searchsorted(mins, close_m))
            fill = None
            for i in range(i0, min(len(mins), i0 + P["cancel_min"])):
                if mins[i] >= flat: break
                if (dirn < 0 and l[i] <= tgt) or (dirn > 0 and h[i] >= tgt): break
                hit = (h[i] >= ent + TICK) if dirn < 0 else (l[i] <= ent - TICK)
                if hit and not blk(i): fill = i; break
            if fill is None: continue
            slip = P["slip_ticks"] * TICK; st = stop; exit_px = None; why = None; be = False
            for i in range(fill, len(mins)):
                if mins[i] >= flat or pre(i):
                    exit_px, why = c[i] - dirn * slip, "flat" if mins[i] >= flat else "news"; break
                adverse = h[i] >= st if dirn < 0 else l[i] <= st
                if adverse:
                    exit_px, why = st - dirn * slip, ("be" if be else "stop"); break
                if i == fill: continue
                fav = (l[i] <= tgt - TICK) if dirn < 0 else (h[i] >= tgt + TICK)
                if fav:
                    exit_px, why = tgt, "target"; break
                if not be and ((dirn < 0 and l[i] <= ent - P["be_at_r"] * R) or (dirn > 0 and h[i] >= ent + P["be_at_r"] * R)):
                    st = ent + dirn * P["be_to_r"] * R; be = True
            if exit_px is None: exit_px, why = c[-1] - dirn * slip, "flat"
            usd = q * ((exit_px - ent) * dirn * PV - COST)
            pnl += usd; wins += usd > 0; losses += usd <= 0
            busy_until = mins[i] + 1
            trades.append(dict(date=d, side=dirn, ent=ent, exit=exit_px, why=why, q=q, R_pts=R, usd=usd,
                               r=(exit_px - ent) * dirn / R))
    return pd.DataFrame(trades)


def metrics(t, days):
    if not len(t): return dict(trades=0)
    usd = t.usd.to_numpy(); eq = np.r_[0, usd.cumsum()]; dd = (eq - np.maximum.accumulate(eq)).min()
    daily = t.groupby("date").usd.sum().reindex(days, fill_value=0.0)
    sd = daily.std(); down = np.sqrt((np.minimum(daily, 0) ** 2).mean())
    w, ls = usd[usd > 0], usd[usd <= 0]
    return dict(trades=len(t), per_year=round(len(t) / len(days) * 252, 1), win=round((usd > 0).mean(), 3),
                avg_usd=round(usd.mean(), 2), avg_r=round(t.r.mean(), 3), total=round(usd.sum(), 0),
                per_day=round(usd.sum() / len(days), 2), pf=round(w.sum() / -ls.sum(), 3) if ls.sum() else None,
                rr=round(w.mean() / -ls.mean(), 2) if len(w) and len(ls) else None, max_dd=round(dd, 0),
                sharpe=round(daily.mean() / sd * np.sqrt(252), 2) if sd else None,
                sortino=round(daily.mean() / down * np.sqrt(252), 2) if down else None,
                exits=t.why.value_counts().to_dict())


if __name__ == "__main__":
    split = sys.argv[1] if len(sys.argv) > 1 else "in_sample"
    assert split in ("in_sample", "validation"), "holdout is locked"
    risk = float(sys.argv[2]) if len(sys.argv) > 2 else 175.0
    rth, atr = prep(load_ohlcv(f"data/{split}/mnq_1m.parquet")); news, fomc = news_times()
    days = sorted(d for d in set(rth.index.date) if np.isfinite(atr.get(d, np.nan)))
    base = dict(BASE, risk=risk)
    h = hashlib.sha1(json.dumps(base, sort_keys=True).encode()).hexdigest()[:10]
    print(f"ORB fade v0.9 - {split} - {len(days)} days - config {h} - ATR median {atr.median():.0f}")
    variants = [("BASE (user rules)", {}),
                ("stress: 2-tick slip", dict(slip_ticks=2)),
                ("filter: skip range > 0.50 ATR", dict(max_range_atr=0.50)),
                ("filter: skip range > 0.35 ATR", dict(max_range_atr=0.35)),
                ("filter: skip range < 0.15 ATR", dict(min_range_atr=0.15)),
                ("filter: sweep >= 0.03 ATR beyond edge", dict(min_sweep_atr=0.03)),
                ("filter: reclaim within 3 bars of cross", dict(max_bars_since_cross=3)),
                ("filter: skip FOMC/CPI/NFP days", dict(skip_news_days=True)),
                ("window: setups until 11:30", dict(sig_end=690))]
    out = {}
    for name, ch in variants:
        t = run(rth, atr, dict(base, **ch), news, fomc); m = metrics(t, days); out[name] = m
        print(f"{name:42s} {m}")
        if name.startswith("BASE") and len(t):
            print("   by year:", {y: (len(g), round(g.usd.sum()), round(g.r.mean(), 2)) for y, g in t.groupby(pd.to_datetime(t.date).dt.year)})
            print("   by side:", {("long" if s > 0 else "short"): (len(g), round(g.usd.sum())) for s, g in t.groupby("side")})
            print(f"   avg contracts {t.q.mean():.2f}, avg R {t.R_pts.mean():.1f} pts")
    os.makedirs("reports", exist_ok=True)
    with open(f"reports/orb_fade_v09_{split}_{h}.json", "w") as f:
        json.dump(dict(config=base, hash=h, rule_version="0.9 (proposed)", split=split, results=out), f, indent=1, default=str)
