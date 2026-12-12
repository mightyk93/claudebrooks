"""B + close > TRAMA200 (5m) on VALIDATION (2025-01-01 -> 2026-06-30), with in-sample for comparison.
Sizing variants (user request):
  cap15_skip : 10 MNQ if stop <= 15 pts, else skip.
  cap15_2mnq : 10 MNQ if stop <= 15 pts, else 2 MNQ.
  flat10     : 10 MNQ always (previous run).
Indicators are computed on in-sample + validation joined, so TRAMA200 is warmed up at 2025-01-01.
Also: C2 with a LuxAlgo-style order block (lowest-low candle of the leg before the break), in-sample only.
"""
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
m = __import__("08_trama_feasibility")
n9 = __import__("09_trama_filter_ob_liquidity")
from brooks.data.loader import load_ohlcv, resample

PV, COMM = 2.0, 1.20
SIZERS = {
    "flat10": lambda risk: 10,
    "cap15_skip": lambda risk: 10 if risk <= 15 else 0,
    "cap15_2mnq": lambda risk: 10 if risk <= 15 else 2,
}


def trades(d, fn):
    rows = []
    for side, dd in ((1, d), (-1, m.mirror(d))):
        tr = [m.trama(dd["c"], k) for k in (20, 50, 200)]
        for i, pnl, risk, j in fn(dd, tr):
            rows.append(dict(i=i, j=j, side=side, pnl=pnl, risk=risk, date=dd["tdate"][i], ts=dd["idx"][i]))
    return pd.DataFrame(rows).sort_values("i")


def score(name, t, d, sizer, lo, hi):
    t = t[(t.date >= lo) & (t.date <= hi)].copy()
    t["qty"] = t.risk.map(sizer); t = t[t.qty > 0]
    keep, last_j, day, nn, losses = [], -1, None, 0, 0
    for r in t.itertuples():
        if r.date != day: day, nn, losses = r.date, 0, 0
        if r.i <= last_j or nn >= 2 or losses >= 2: continue
        keep.append(r.Index); last_j = r.j; nn += 1; losses += r.pnl <= 0
    t = t.loc[keep].copy()
    t["usd"] = t.qty * (t.pnl * PV - COMM)
    rth = (d["mins"] >= 570) & (d["mins"] < 960)
    alld = sorted(x for x in set(d["tdate"][rth]) if lo <= x <= hi)
    daily = t.groupby("date").usd.sum().reindex(alld, fill_value=0)
    eq = t.usd.cumsum(); mdd = (eq - eq.cummax()).min() if len(t) else 0
    print(f"{name}: n={len(t)} ({len(t)/len(alld):.2f}/day) win={np.mean(t.usd>0):.1%} "
          f"avg$={t.usd.mean():+.1f} $/day={t.usd.sum()/len(alld):+.2f} total=${t.usd.sum():,.0f} "
          f"long/short={int((t.side>0).sum())}/{int((t.side<0).sum())} qty10/2={int((t.qty==10).sum())}/{int((t.qty==2).sum())} "
          f"days>=50={np.mean(daily>=50):.1%} maxDD=${mdd:,.0f} worst=${t.usd.min():,.0f}")
    return t


def _setup_c_variant(d, tr, bars_per_day, tf_min):
    o, h, l, c = d["o"], d["h"], d["l"], d["c"]
    n = len(c); t20, t50 = tr[0], tr[1]
    atr = n9.atr14(d); pdl, onl = n9.day_levels(d)
    TICK = 0.25; max_bars = 120 // tf_min
    lows, highs, obs = [], [], []
    last_sh, last_sl_idx = None, None
    swept_day, pend, out, busy = {}, None, [], -1
    for i in range(n):
        k = i - 3
        if k >= 3:
            if l[k] < l[k-3:k].min() and l[k] < l[k+1:i+1].min(): lows.append((l[k], i)); last_sl_idx = k
            if h[k] > h[k-3:k].max() and h[k] > h[k+1:i+1].max(): highs.append((h[k], i)); last_sh = h[k]
        lows = [x for x in lows if i - x[1] <= bars_per_day]
        highs = [x for x in highs if i - x[1] <= bars_per_day and h[i] <= x[0]]
        obs = [z for z in obs if c[i] >= z[0]]
        if last_sh is not None and c[i] > last_sh and c[i-1] <= last_sh and c[i] - o[i] >= 0.5 * atr[i]:
            a = last_sl_idx if last_sl_idx is not None and last_sl_idx < i else max(i - 10, 0)
            j = a + int(np.argmin(l[a:i])) if i > a else i - 1
            obs.append([l[j], h[j]]); last_sh = None
        lv = [x[0] for x in lows]
        for key, val in (("pdl", pdl[i]), ("onl", onl[i])):
            if not np.isnan(val) and not swept_day.get((d["tdate"][i], key)): lv.append(val)
        swept = [v for v in lv if l[i] < v]
        if swept:
            for key, val in (("pdl", pdl[i]), ("onl", onl[i])):
                if not np.isnan(val) and l[i] < val: swept_day[(d["tdate"][i], key)] = True
            lows = [x for x in lows if l[i] >= x[0]]
            if c[i] > max(swept) and n9.START <= d["mins"][i] < n9.END:
                pend = (i, l[i], any(z[0] <= l[i] <= z[1] for z in obs))
        if pend and i > busy:
            s, sl, ob_ok = pend
            if i - s > 6 or d["tdate"][i] != d["tdate"][s] or l[i] < sl: pend = None
            elif c[i] > t20[i] and ob_ok and i + 1 < n and d["tdate"][i+1] == d["tdate"][i] and d["mins"][i] < n9.END:
                px = o[i+1]
                tgt = t50[i] if t50[i] > px + TICK else min([x[0] for x in highs if x[0] > px + TICK], default=np.nan)
                pend = None
                if np.isnan(tgt): continue
                r = m.run_trade(d, i + 1, None, sl - 2 * TICK, tgt, n9.FLAT, max_bars=max_bars, stop_entry=False)
                if r: out.append((i, *r)); busy = r[2]
    return out


if __name__ == "__main__":
    import datetime as dt
    ins = load_ohlcv("data/in_sample/mnq_1m.parquet")
    val = load_ohlcv("data/validation/mnq_1m.parquet")
    d = m.prep(resample(pd.concat([ins, val]).sort_index(), "5min"))
    tb = trades(d, lambda dd, tr: n9.setup_b_filtered(dd, tr, "above"))
    IS = (dt.date(2021, 1, 1), dt.date(2024, 12, 31)); VA = (dt.date(2025, 1, 1), dt.date(2026, 6, 30))
    for nm, sz in SIZERS.items():
        score(f"B200 in-sample  {nm}", tb, d, sz, *IS)
        score(f"B200 VALIDATION {nm}", tb, d, sz, *VA)
    vt = score("B200 VALIDATION cap15_2mnq (list)", tb, d, SIZERS["cap15_2mnq"], *VA)
    vt[["ts", "side", "risk", "qty", "pnl", "usd"]].to_csv("reports/b200_validation_trades.csv", index=False)
    dis = m.prep(resample(ins, "5min"))
    tc = trades(dis, lambda dd, tr: _setup_c_variant(dd, tr, 288, 5))
    for nm, sz in SIZERS.items():
        score(f"C2-LuxOB in-sample {nm}", tc, dis, sz, *IS)
