"""Exploratory, IN-SAMPLE ONLY (2021-2024). Not rules.
1) Setup B + 200 TRAMA trend filter.
2) Setup C: SSL sweep (+ optional bullish order block) then close above TRAMA20 (Drat component 2).
All scored at a FIXED 10 MNQ (= 1 NQ) against the $50-200/day goal.

Definitions (long side; shorts = mirrored data):
- Swing low: low[k] < lows of 3 bars each side; known only at k+3 (causal).
- SSL (sell-side liquidity): active swing lows from the last 24h, prior RTH day low (PDL),
  overnight low (18:00-09:30, known from 09:30). Removed once traded through.
- BSL: same for highs (used as fallback target).
- SSL sweep: bar trades below an SSL level and closes back above it.
- Bullish order block: last down-close candle within 10 bars before a bar that closes above the
  most recent confirmed swing high (break of structure) with body >= 0.5*ATR14. Zone = [low, high].
  Invalid once a bar closes below zone low.
- C1: SSL sweep, then a close above TRAMA20 within 6 bars -> enter next open.
- C2: C1 + sweep bar low inside an active bullish OB zone.
  Stop = sweep low - 2 ticks. Target = TRAMA50 if above entry, else nearest BSL. Time exit 2h.
"""
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
m = __import__("08_trama_feasibility")
from brooks.data.loader import load_ohlcv, resample

QTY, TICK, PV, COMM = 10, 0.25, 2.0, 1.20
START, END, FLAT = 9*60+35, 15*60, 15*60+50


def atr14(d):
    pc = np.r_[d["c"][0], d["c"][:-1]]
    tr = np.maximum.reduce([d["h"] - d["l"], np.abs(d["h"] - pc), np.abs(d["l"] - pc)])
    return pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().to_numpy()


def day_levels(d):
    """Prior RTH low and overnight low per bar (NaN until known)."""
    mins, td, l = d["mins"], d["tdate"], d["l"]
    rth = (mins >= 570) & (mins < 960)
    df = pd.DataFrame({"td": td, "l": l, "rth": rth, "on": ~rth & ((mins >= 1080) | (mins < 570))})
    rth_low = df[df.rth].groupby("td").l.min()
    on_low = df[df.on].groupby("td").l.min()
    dates = sorted(set(td))
    prev = {dt: rth_low.get(dates[k-1], np.nan) if k else np.nan for k, dt in enumerate(dates)}
    pdl = np.array([prev[x] for x in td])
    onl = np.where(rth, np.array([on_low.get(x, np.nan) for x in td]), np.nan)
    return pdl, onl


def setup_c(d, tr, need_ob, bars_per_day, tf_min):
    o, h, l, c = d["o"], d["h"], d["l"], d["c"]
    n = len(c); t20, t50 = tr[0], tr[1]
    atr = atr14(d); pdl, onl = day_levels(d)
    max_bars = 120 // tf_min
    lows, highs = [], []            # active swing levels: (price, confirm_idx)
    obs = []                         # active bullish OB zones: [lo, hi]
    last_sh = None                   # most recent confirmed swing high price
    swept_day = {}                   # (date, 'pdl'/'onl') -> swept
    pend = None                      # (sweep_idx, sweep_low, ob_ok)
    out, busy = [], -1
    for i in range(n):
        k = i - 3                    # confirm fractals at i
        if k >= 3:
            if l[k] < l[k-3:k].min() and l[k] < l[k+1:i+1].min(): lows.append((l[k], i))
            if h[k] > h[k-3:k].max() and h[k] > h[k+1:i+1].max(): highs.append((h[k], i)); last_sh = h[k]
        lows = [x for x in lows if i - x[1] <= bars_per_day]
        highs = [x for x in highs if i - x[1] <= bars_per_day and h[i] <= x[0]] if i else highs
        # order blocks
        obs = [z for z in obs if c[i] >= z[0]]
        if last_sh is not None and c[i] > last_sh and c[i-1] <= last_sh and c[i] - o[i] >= 0.5 * atr[i]:
            for j in range(i - 1, max(i - 11, 0), -1):
                if c[j] < o[j]: obs.append([l[j], h[j]]); break
            last_sh = None
        # SSL sweep
        lv = [x[0] for x in lows]
        for key, val in (("pdl", pdl[i]), ("onl", onl[i])):
            if not np.isnan(val) and not swept_day.get((d["tdate"][i], key)): lv.append(val)
        swept = [v for v in lv if l[i] < v]
        if swept:
            for key, val in (("pdl", pdl[i]), ("onl", onl[i])):
                if not np.isnan(val) and l[i] < val: swept_day[(d["tdate"][i], key)] = True
            lows = [x for x in lows if l[i] >= x[0]]
            if c[i] > max(swept) and START <= d["mins"][i] < END:
                ob_ok = any(z[0] <= l[i] <= z[1] for z in obs)
                pend = (i, l[i], ob_ok)
        # trigger: close above TRAMA20 within 6 bars of sweep
        if pend and i > busy:
            s, sl, ob_ok = pend
            if i - s > 6 or d["tdate"][i] != d["tdate"][s] or l[i] < sl: pend = None
            elif c[i] > t20[i] and (ob_ok or not need_ob) and i + 1 < n and d["tdate"][i+1] == d["tdate"][i] \
                    and d["mins"][i] < END:
                entry_px = o[i+1]
                tgt = t50[i] if t50[i] > entry_px + TICK else min([x[0] for x in highs if x[0] > entry_px + TICK], default=np.nan)
                pend = None
                if np.isnan(tgt): continue
                r = m.run_trade(d, i + 1, None, sl - 2 * TICK, tgt, FLAT, max_bars=max_bars, stop_entry=False)
                if r: out.append((i, *r)); busy = r[2]
    return out


def setup_b_filtered(d, tr, mode):
    """B + 200 TRAMA filter. mode 'above': close > TRAMA200. 'slope': TRAMA200 rising over 20 bars."""
    t200 = tr[2]
    ok = d["c"] > t200 if mode == "above" else t200 > np.r_[np.full(20, np.inf), t200[:-20]]
    res = m.setup_b(d, tr)
    return [r for r in res if ok[r[0]]]


def evaluate(name, d, fn):
    rows = []
    for side, dd in ((1, d), (-1, m.mirror(d))):
        tr = [m.trama(dd["c"], k) for k in (20, 50, 200)]
        for i, pnl, risk, j in fn(dd, tr):
            rows.append(dict(i=i, j=j, pnl=pnl, risk=risk, date=dd["tdate"][i]))
    t = pd.DataFrame(rows).sort_values("i")
    keep, last_j, day, nn, losses = [], -1, None, 0, 0
    for r in t.itertuples():
        if r.date != day: day, nn, losses = r.date, 0, 0
        if r.i <= last_j or nn >= 2 or losses >= 2: continue
        keep.append(r.Index); last_j = r.j; nn += 1; losses += r.pnl <= 0
    t = t.loc[keep].copy()
    t["usd"] = QTY * (t.pnl * PV - COMM)
    t["risk_usd"] = QTY * t.risk * PV
    days = pd.Series(d["tdate"][(d["mins"] >= 570) & (d["mins"] < 960)]).nunique()
    daily = t.groupby("date").usd.sum().reindex(sorted(set(d["tdate"][(d["mins"] >= 570) & (d["mins"] < 960)])), fill_value=0)
    eq = t.usd.cumsum(); dd = (eq - eq.cummax()).min()
    print(f"{name}: n={len(t)} ({len(t)/days:.2f}/day) win={np.mean(t.usd>0):.1%} "
          f"avg$/trade={t.usd.mean():+.1f} $/day={t.usd.sum()/days:+.1f} total=${t.usd.sum():,.0f} "
          f"risk$ med={t.risk_usd.median():.0f} days$50-200+={np.mean(daily>=50):.1%} "
          f"losing_days={np.mean(daily<0):.1%} maxDD=${dd:,.0f}")
    sys.stdout.flush()


if __name__ == "__main__":
    raw = load_ohlcv("data/in_sample/mnq_1m.parquet")
    for tf, tfm in (("5min", 5), ("1min", 1)):
        d = m.prep(raw if tf == "1min" else resample(raw, tf))
        bpd = 1440 // tfm
        evaluate(f"B baseline {tf}", d, m.setup_b)
        evaluate(f"B + close>TRAMA200 {tf}", d, lambda dd, tr: setup_b_filtered(dd, tr, "above"))
        evaluate(f"B + TRAMA200 rising {tf}", d, lambda dd, tr: setup_b_filtered(dd, tr, "slope"))
        evaluate(f"C1 SSL sweep + TRAMA20 {tf}", d, lambda dd, tr: setup_c(dd, tr, False, bpd, tfm))
        evaluate(f"C2 SSL sweep + OB + TRAMA20 {tf}", d, lambda dd, tr: setup_c(dd, tr, True, bpd, tfm))
