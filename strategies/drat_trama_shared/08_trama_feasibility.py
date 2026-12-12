"""Feasibility scan of the user's TRAMA/Heikin-Ashi material (Drat system), IN-SAMPLE ONLY.
Not a rule: exploratory numbers to decide whether to formalise setups in params.yaml.

A  HA doji reversal ("The Setup"): >=3 of last 4 HA candles against, then HA doji;
   stop-entry 1 tick beyond doji HA high, valid next bar only; stop 2 ticks beyond doji HA low;
   target = nearest TRAMA(20/50/200) beyond entry.
B  Quick reversal: price below TRAMA20 >= 6 bars, then closes above it; TRAMA50 10-60 pts above;
   enter next open, TP = TRAMA50 at signal, stop = 12-bar low - 2 ticks, time exit 12 bars.
Shorts via mirrored data. Costs: 1 tick slip on stop fills, $1.20 RT per micro.
Sizing for $: floor(125 / ((risk+0.5)*2)), max 30 micros. Max 2 trades & 2 losses per day.
"""
import sys
import numpy as np
import pandas as pd
from brooks.data.loader import load_ohlcv, resample

ET, TICK, PV, COMM = "America/New_York", 0.25, 2.0, 1.20


def trama(src, length):
    hi = pd.Series(src).rolling(length).max().to_numpy()
    lo = pd.Series(src).rolling(length).min().to_numpy()
    hh = np.r_[0, np.diff(hi)] > 0
    ll = np.r_[0, np.diff(lo)] < 0
    tc = pd.Series((hh | ll).astype(float)).rolling(length).mean().fillna(0).to_numpy() ** 2
    out = np.empty_like(src); out[0] = src[0]
    for i in range(1, len(src)):
        out[i] = out[i - 1] + tc[i] * (src[i] - out[i - 1])
    return out


def heikin(o, h, l, c):
    hc = (o + h + l + c) / 4
    ho = np.empty_like(o); ho[0] = (o[0] + c[0]) / 2
    for i in range(1, len(o)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    return ho, np.maximum.reduce([h, ho, hc]), np.minimum.reduce([l, ho, hc]), hc


def prep(df):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    t = df.index.tz_convert(ET)
    mins = t.hour * 60 + t.minute
    return dict(o=o, h=h, l=l, c=c, mins=np.asarray(mins),
                tdate=np.asarray((t + pd.Timedelta(hours=6)).date), idx=df.index)


def mirror(d):
    m = dict(d); m["o"], m["c"] = -d["o"], -d["c"]; m["h"], m["l"] = -d["l"], -d["h"]; return m


def run_trade(d, i_entry, entry, stop, target, flat_min, max_bars=None, stop_entry=True):
    """Long only. Returns (pnl_pts, risk_pts, exit_i) or None if no fill."""
    o, h, l = d["o"], d["h"], d["l"]
    i = i_entry
    if stop_entry:
        if h[i] < entry: return None
        fill = max(entry, o[i]) + TICK
    else:
        fill = o[i]
    risk = fill - stop
    if risk <= 0 or target <= fill: return None
    j = i
    while True:
        if l[j] <= stop:
            return min(stop, o[j]) - TICK - fill, risk, j
        if h[j] > target:
            return target - fill, risk, j
        nxt = j + 1
        if (nxt >= len(o) or d["tdate"][nxt] != d["tdate"][i] or d["mins"][nxt] >= flat_min
                or (max_bars and nxt - i >= max_bars)):
            return d["c"][j] - fill, risk, j
        j = nxt


def setup_a(d, tr, start=9*60+35, end=15*60, flat=15*60+50):
    ho, hh, hl, hc = heikin(d["o"], d["h"], d["l"], d["c"])
    body, rng = np.abs(hc - ho), hh - hl
    doji = (rng > 0) & (body <= 0.15 * rng)
    bear = (hc < ho).astype(int)
    prior = pd.Series(bear).shift(1).rolling(4).sum().to_numpy() >= 3
    sig = np.where(doji & prior & (d["mins"] >= start) & (d["mins"] < end))[0]
    out = []
    for i in sig:
        if i + 1 >= len(d["o"]) or d["tdate"][i + 1] != d["tdate"][i]: continue
        entry, stop = hh[i] + TICK, hl[i] - 2 * TICK
        cands = [x[i] for x in tr if x[i] > entry + TICK]
        if not cands: continue
        r = run_trade(d, i + 1, entry, stop, min(cands), flat)
        if r: out.append((i, *r))
    return out


def setup_b(d, tr, start=9*60+35, end=15*60, flat=15*60+50):
    t20, t50 = tr[0], tr[1]
    below = (d["c"] < t20).astype(int)
    run6 = pd.Series(below).shift(1).rolling(6).sum().to_numpy() == 6
    flip = run6 & (d["c"] > t20)
    gap = t50 - d["c"]
    sig = np.where(flip & (gap >= 10) & (gap <= 60) & (d["mins"] >= start) & (d["mins"] < end))[0]
    low12 = pd.Series(d["l"]).rolling(12).min().to_numpy()
    out = []
    for i in sig:
        if i + 1 >= len(d["o"]) or d["tdate"][i + 1] != d["tdate"][i]: continue
        r = run_trade(d, i + 1, None, low12[i] - 2 * TICK, t50[i], flat, max_bars=12, stop_entry=False)
        if r: out.append((i, *r))
    return out


def evaluate(name, d, fn):
    rows = []
    for side, dd in ((1, d), (-1, mirror(d))):
        tr = [trama(dd["c"], n) for n in (20, 50, 200)]
        for i, pnl, risk, j in fn(dd, tr):
            rows.append(dict(i=i, j=j, side=side, pnl=pnl, risk=risk, date=dd["tdate"][i]))
    t = pd.DataFrame(rows).sort_values("i")
    # daily limits: no overlap, max 2 trades, stop after 2 losses
    keep, last_j, day, n, losses = [], -1, None, 0, 0
    for r in t.itertuples():
        if r.date != day: day, n, losses = r.date, 0, 0
        if r.i <= last_j or n >= 2 or losses >= 2: continue
        keep.append(r.Index); last_j = r.j; n += 1; losses += r.pnl <= 0
    t = t.loc[keep].copy()
    t["qty"] = np.minimum(30, np.floor(125 / ((t.risk + 0.5) * PV)))
    t = t[t.qty >= 1]
    t["usd"] = t.qty * (t.pnl * PV - COMM)
    t["r_net"] = (t.pnl * PV - COMM) / (t.risk * PV)
    days = pd.Series(d["tdate"][(d["mins"] >= 570) & (d["mins"] < 960)]).nunique()
    daily = t.groupby("date").usd.sum()
    print(f"{name}: trades={len(t)} ({len(t)/days:.2f}/day) win={np.mean(t.usd>0):.1%} "
          f"avgR={t.r_net.mean():+.3f} risk_pts med={t.risk.median():.1f} "
          f"$total={t.usd.sum():,.0f} $/RTHday={t.usd.sum()/days:+.1f} "
          f"days_traded={len(daily)}/{days} days_100+={np.mean(daily>=100):.1%} days_neg={np.mean(daily<0):.1%}")


if __name__ == "__main__":
    raw = load_ohlcv("data/in_sample/mnq_1m.parquet")
    for tf in ("1min", "5min"):
        df = raw if tf == "1min" else resample(raw, tf)
        d = prep(df)
        evaluate(f"A HA-doji {tf}", d, setup_a)
        evaluate(f"B quick-rev {tf}", d, setup_b)
        sys.stdout.flush()


def setup_a_minrr(d, tr, start=9*60+35, end=15*60, flat=15*60+50):
    """A, but skip if nearest TRAMA target is closer than the stop distance (reward < 1R)."""
    ho, hh, hl, hc = heikin(d["o"], d["h"], d["l"], d["c"])
    body, rng = np.abs(hc - ho), hh - hl
    doji = (rng > 0) & (body <= 0.15 * rng)
    prior = pd.Series((hc < ho).astype(int)).shift(1).rolling(4).sum().to_numpy() >= 3
    sig = np.where(doji & prior & (d["mins"] >= start) & (d["mins"] < end))[0]
    out = []
    for i in sig:
        if i + 1 >= len(d["o"]) or d["tdate"][i + 1] != d["tdate"][i]: continue
        entry, stop = hh[i] + TICK, hl[i] - 2 * TICK
        cands = [x[i] for x in tr if x[i] - entry >= entry - stop]
        if not cands: continue
        r = run_trade(d, i + 1, entry, stop, min(cands), flat)
        if r: out.append((i, *r))
    return out


def setup_b2(d, tr, start=9*60+35, end=15*60, flat=15*60+50, look=12):
    """Doc 'System Parameters': waterfall, reversal breaks TRAMA20, fails (closes back below),
    enter on the SECOND close above TRAMA20 within `look` bars. TP TRAMA50 (10-60 pts), stop 12-bar low."""
    t20, t50 = tr[0], tr[1]
    above = d["c"] > t20
    run6 = pd.Series((~above).astype(int)).shift(1).rolling(6).sum().to_numpy() == 6
    first = np.where(run6 & above)[0]
    low12 = pd.Series(d["l"]).rolling(12).min().to_numpy()
    out, used = [], -1
    for f0 in first:
        if f0 <= used: continue
        k = f0 + 1
        while k < len(above) and k <= f0 + look and above[k]: k += 1   # still above
        if k >= len(above) or k > f0 + look: continue                   # never failed
        k2 = k + 1
        while k2 < len(above) and k2 <= f0 + look and not above[k2]: k2 += 1
        if k2 >= len(above) or k2 > f0 + look: continue
        i = k2; used = i
        gap = t50[i] - d["c"][i]
        if not (10 <= gap <= 60 and start <= d["mins"][i] < end): continue
        if i + 1 >= len(d["o"]) or d["tdate"][i + 1] != d["tdate"][i] or d["tdate"][f0] != d["tdate"][i]: continue
        r = run_trade(d, i + 1, None, low12[i] - 2 * TICK, t50[i], flat, max_bars=12, stop_entry=False)
        if r: out.append((i, *r))
    return out


def variants():
    raw = load_ohlcv("data/in_sample/mnq_1m.parquet")
    for tf in ("1min", "5min"):
        d = prep(raw if tf == "1min" else resample(raw, tf))
        evaluate(f"A' HA-doji reward>=1R {tf}", d, setup_a_minrr)
        evaluate(f"B2 second-breakout {tf}", d, setup_b2)
