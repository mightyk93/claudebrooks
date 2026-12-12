"""ORB rebuilt in ATR units (user request). Exploratory; IN-SAMPLE by default. Rules fixed before the run.

ATR    = mean true range of the prior 14 completed RTH sessions (09:30-16:00), causal.
Scale  = playbook point values divided by the in-sample median ATR (244.6 pts):
         range filter 0.27 ATR (=65), stop 0.08 ATR (=20), target 0.16 ATR (=40), breakeven at +0.08 ATR (=+20).
Entry  = playbook ORB option A (first 5m close beyond the 09:30-09:45 range, bars closing 09:50-11:00, next open).
Manage = 3-MNQ-style version that held up best: breakeven + 15-minute kill switch, no probe.
Size   = contracts = min(3, floor($125 / (stop_pts * $2))); skip if 0. Day: 1 win and done; lock -$120 or 3 losses
         (with variable size the lock is 'stop after 2 losses or day <= -$240', see DAY_LOCK).
Costs  = 1-tick slip on market/stop fills, $1.20 RT per micro. Sensitivity rows vary one multiple at a time.
"""
import os, sys, datetime as dt
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
P = __import__("11_playbook_backtest")
M = __import__("12_playbook_v2_management")
from brooks.data.loader import load_ohlcv

ET, PV, RISK, MAXQ, DAY_LOCK = "America/New_York", 2.0, 125.0, 3, -240.0


def daily_atr(raw):
    et = raw.index.tz_convert(ET); m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    g = raw[sel].groupby(et[sel].date).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    tr = np.maximum(g.h - g.l, np.maximum((g.h - g.c.shift()).abs(), (g.l - g.c.shift()).abs()))
    return tr.rolling(14).mean().shift(1)          # known before today's open


def backtest(raw, lo, hi, fomc_days, k_range, k_stop, k_tgt, k_be, fixed_pts=None):
    df, m5, m15 = P.build(raw)
    ism = P.ism_days([lo, hi]); atr = daily_atr(raw)
    rows, days = [], []
    for td, g in df.groupby("td"):
        if not (lo <= td <= hi): continue
        mins = g.et.dt.hour.to_numpy() * 60 + g.et.dt.minute.to_numpy()
        sel = (mins >= 570) & (mins < 960); rth = g[sel]
        if len(rth) < 300: continue
        a = atr.get(td, np.nan)
        if np.isnan(a): continue
        days.append(td); rm = mins[sel]
        if fixed_pts: rng_max, S, T, BE = fixed_pts
        else: rng_max, S, T, BE = k_range * a, k_stop * a, k_tgt * a, k_be * a
        qty = int(min(MAXQ, np.floor(RISK / (S * PV)))) if not fixed_pts else 3
        if qty < 1: continue
        P.ORB_MAX = rng_max
        d5 = m5.loc[rth.index[0]:rth.index[-1]]
        fomc = td in fomc_days
        o, h, l, c = (rth[k].to_numpy() for k in ("open", "high", "low", "close"))
        end5 = (rm + 1) % 5 == 0
        k_flat = int(np.searchsorted(rm, 13 * 60 + 57 if fomc else 15 * 60 + 49, side="right") - 1)
        sigs = sorted(P.day_signals(rth, d5, m15, None, fomc, td in ism, {"setup": "orbA"}), key=lambda x: x[0])
        busy, wins, losses, day_usd = -1, 0, 0, 0.0
        for ts, side, _ in sigs:
            if wins >= 1 or losses >= 2 or day_usd <= DAY_LOCK: break
            k0 = int(np.searchsorted(rth.index, ts))
            if k0 >= k_flat or k0 <= busy: continue
            O, H, L, C = (o, h, l, c) if side > 0 else (-o, -l, -h, -c)
            usd, worst, kx = M.manage(O, H, L, C, end5, k0, k_flat, S, T, mode="v2", probe=False, qty3=qty, be_at=BE)
            rows.append(dict(td=td, usd=usd, worst=worst, qty=qty, stop=S))
            busy = kx; day_usd += usd; wins += usd > 0; losses += usd <= 0
    return pd.DataFrame(rows), days


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "in_sample"
    assert which == "in_sample", "validation/holdout not approved for this hypothesis"
    raw = load_ohlcv("data/in_sample/mnq_1m.parquet")
    lo, hi = dt.date(2021, 1, 1), dt.date(2024, 12, 31)
    news = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
    fomc = {pd.Timestamp(x).tz_convert(ET).date() for x, e in zip(news.ts, news.event) if e.startswith("FOMC")}
    runs = [("CANDIDATE range .27 / stop .08 / tgt .16 / BE .08", (0.27, 0.08, 0.16, 0.08)),
            ("sens stop .06 / tgt .12 / BE .06", (0.27, 0.06, 0.12, 0.06)),
            ("sens stop .10 / tgt .20 / BE .10", (0.27, 0.10, 0.20, 0.10)),
            ("sens range .20", (0.20, 0.08, 0.16, 0.08)),
            ("sens range .35", (0.35, 0.08, 0.16, 0.08)),
            ("sens no range filter", (99, 0.08, 0.16, 0.08))]
    for name, k in runs:
        t, days = backtest(raw, lo, hi, fomc, *k)
        M.report(f"[in_sample] {name}", t, days)
        if name.startswith("CANDIDATE"):
            t["yr"] = pd.to_datetime(t.td).dt.year
            print(t.groupby("yr").agg(trades=("usd", "size"), usd=("usd", "sum"), win=("usd", lambda x: (x > 0).mean()),
                                       stop_pts=("stop", "median"), qty=("qty", "median")).round(2).to_string())
    t, days = backtest(raw, lo, hi, fomc, 0, 0, 0, 0, fixed_pts=(65, 20, 40, 20))
    M.report("[in_sample] reference: fixed points 65/20/40/BE20, 3 MNQ (same day rules)", t, days)
