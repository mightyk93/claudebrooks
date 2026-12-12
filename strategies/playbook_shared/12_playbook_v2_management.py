"""Playbook v2 ('loss reduction / anti-martingale') in-trade management on top of v1 setups. Exploratory; IN-SAMPLE.
Setups (from 11_playbook_backtest.py): ORB option A, fixed 20-pt stop, +40 target; VWAP/21EMA, fixed 15-pt stop, +30.

v2 management (long; shorts mirrored), 1-minute path:
  probe : 1 MNQ at entry (next open +1 tick), initial stop S.
  add   : +2 MNQ when price reaches +A pts from probe fill (stop order, +1 tick slip); ORB A=10, VWAP A=8.
          On add, stop -> blended average entry (fill + 2A/3; the playbook's '+3.3' is a math slip, it is +6.7 at A=10).
  be    : at +T/2 pts from probe fill, stop -> average entry + 1 tick.
  kill  : 3 consecutive completed 5m bars without a new favourable extreme -> exit at that bar's close (-1 tick).
  target: all contracts at +T from probe fill.
Alt (VWAP 'scale-out'): 3 MNQ at entry, 2 off at +15, stop -> entry on the last 1, last 1 at +30.
Day rules v2: 1 win and done; lock at day P&L <= -$120 or 3 losses. Baseline rows use v1 day rules
(3 MNQ all in, 1 win, 2 losses). Costs: 1-tick slip on market/stop fills, $1.20 RT per micro.
"""
import os, sys, datetime as dt
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
P = __import__("11_playbook_backtest")
from brooks.data.loader import load_ohlcv

TICK, PV, COMM, ET = 0.25, 2.0, 1.20, "America/New_York"


def manage(O, H, L, C, end5, k0, k_flat, S, T, mode, probe=True, add=None, be=True, kill=True, blend=True, qty3=3, be_at=None):
    """Returns (usd, worst_open_usd, exit_k). mode 'v2' or 'base' or 'scaleout'."""
    fill = O[k0] + TICK
    if mode == "base":
        legs = [(qty3, fill)]; probe, add, be, kill = False, None, False, False
    elif mode == "scaleout":
        legs = [(3, fill)]
    else:
        legs = [(1, fill)] if probe else [(qty3, fill)]
    stop = fill - S; tgt = fill + T
    added = False; realized = 0.0; worst = 0.0; best_hi = fill; stale = 0; scaled = False
    for k in range(k0, k_flat + 1):
        qty = sum(q for q, _ in legs); avg = sum(q * p for q, p in legs) / qty
        # stop first (conservative)
        if L[k] <= stop:
            px = min(stop, O[k]) - TICK
            usd = realized + sum(q * (px - p) * PV for q, p in legs) - COMM * (qty + (2 if mode == "scaleout" and scaled else 0))
            worst = min(worst, realized + sum(q * (px - p) * PV for q, p in legs))
            return usd, worst, k
        worst = min(worst, realized + sum(q * (L[k] - p) * PV for q, p in legs))
        if H[k] > tgt:
            usd = realized + sum(q * (tgt - p) * PV for q, p in legs) - COMM * (qty + (2 if scaled else 0))
            return usd, worst, k
        if mode == "scaleout" and not scaled and H[k] > fill + 15:
            realized += 2 * 15 * PV; legs = [(1, fill)]; scaled = True; stop = max(stop, fill + TICK)
            continue
        if mode == "v2":
            if add and not added and probe and H[k] >= fill + add:
                px = max(fill + add, O[k]) + TICK
                legs.append((2, px)); added = True
                qty = 3; avg = (fill + 2 * px) / 3
                if blend: stop = max(stop, avg)
            if be and H[k] >= fill + (be_at if be_at is not None else T / 2):
                stop = max(stop, avg + TICK)
        if kill and end5[k] and k > k0:
            # count a 5m bar as stale when its high did not exceed the prior best
            seg_hi = H[max(k0, k - 4):k + 1].max()
            stale = 0 if seg_hi > best_hi else stale + 1
            best_hi = max(best_hi, seg_hi)
            if stale >= 3:
                px = C[k] - TICK
                usd = realized + sum(q * (px - p) * PV for q, p in legs) - COMM * (qty + (2 if scaled else 0))
                return usd, worst, k
    px = C[k_flat]
    qty = sum(q for q, _ in legs)
    return realized + sum(q * (px - p) * PV for q, p in legs) - COMM * (qty + (2 if scaled else 0)), worst, k_flat


def backtest(raw, specs, lo, hi, fomc_days, day_rule):
    df, m5, m15 = P.build(raw)
    ism = P.ism_days([lo, hi])
    rows, days = [], []
    for td, g in df.groupby("td"):
        if not (lo <= td <= hi): continue
        mins = g.et.dt.hour.to_numpy() * 60 + g.et.dt.minute.to_numpy()
        sel = (mins >= 570) & (mins < 960)
        rth = g[sel]
        if len(rth) < 300: continue
        days.append(td); rm = mins[sel]
        tp = (rth.high + rth.low + rth.close) / 3
        vwap1 = ((tp * rth.volume).cumsum() / rth.volume.cumsum().replace(0, np.nan)).to_numpy()
        d5 = m5.loc[rth.index[0]:rth.index[-1]]
        pos = np.searchsorted(rth.index, d5.index + pd.Timedelta(minutes=4))
        vwap_5 = np.where(pos < len(vwap1), vwap1[np.minimum(pos, len(vwap1) - 1)], np.nan)
        fomc = td in fomc_days
        o, h, l, c = (rth[k].to_numpy() for k in ("open", "high", "low", "close"))
        end5 = (rm + 1) % 5 == 0
        k_flat = int(np.searchsorted(rm, 13 * 60 + 57 if fomc else 15 * 60 + 49, side="right") - 1)
        cands = []
        for sp in specs:
            for ts, side, _ in P.day_signals(rth, d5, m15, vwap_5, fomc, td in ism, {"setup": sp["setup"]}):
                cands.append((ts, sp, side))
        cands.sort(key=lambda x: x[0])
        busy, wins, losses, day_usd = -1, 0, 0, 0.0
        for ts, sp, side in cands:
            if wins >= 1: break
            if day_rule == "v1" and losses >= 2: break
            if day_rule == "v2" and (losses >= 3 or day_usd <= -120): break
            k0 = int(np.searchsorted(rth.index, ts))
            if k0 >= k_flat or k0 <= busy: continue
            O, H, L, C = (o, h, l, c) if side > 0 else (-o, -l, -h, -c)
            usd, worst, kx = manage(O, H, L, C, end5, k0, k_flat, sp["S"], sp["T"], **sp["m"])
            rows.append(dict(td=td, setup=sp["setup"], usd=usd, worst=worst))
            busy = kx; day_usd += usd; wins += usd > 0; losses += usd <= 0
    return pd.DataFrame(rows), days


def report(name, t, days):
    daily = t.groupby("td").usd.sum().reindex(days, fill_value=0.0)
    tro = {}
    for td, g in t.groupby("td"):
        cum, lo_ = 0.0, 0.0
        for r in g.itertuples(): lo_ = min(lo_, cum + r.worst); cum += r.usd
        tro[td] = lo_
    trough = pd.Series(tro).reindex(days, fill_value=0.0)
    eq = daily.cumsum(); mdd = (eq - eq.cummax()).min()
    neg = daily[daily < 0].sum()
    mc = P.mffu_mc(daily.to_numpy(), trough.to_numpy())
    print(f"{name}: trades={len(t)} win={np.mean(t.usd>0):.1%} avg$={t.usd.mean():+.1f} $/day={daily.mean():+.2f} "
          f"total=${daily.sum():,.0f} sum_red_days=${neg:,.0f} worst_day=${daily.min():,.0f} green={np.mean(daily>0):.1%} "
          f">=150={np.mean(daily>=150):.1%} red={np.mean(daily<0):.1%} maxDD=${mdd:,.0f} "
          f"| MFFU60d pass={mc['pass']:.0%} fail={mc['fail']:.0%} timeout={mc['timeout']:.0%}")
    sys.stdout.flush()


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "in_sample"
    assert which in ("in_sample", "validation")
    raw = load_ohlcv(f"data/{which}/mnq_1m.parquet")
    if which == "validation":
        raw = pd.concat([load_ohlcv("data/in_sample/mnq_1m.parquet").iloc[-20000:], raw]).sort_index()
    lo, hi = ((dt.date(2021, 1, 1), dt.date(2024, 12, 31)) if which == "in_sample" else (dt.date(2025, 1, 1), dt.date(2026, 6, 30)))
    news = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
    fomc = {pd.Timestamp(x).tz_convert(ET).date() for x, e in zip(news.ts, news.event) if e.startswith("FOMC")}
    ORB = dict(setup="orbA", S=20, T=40); VW = dict(setup="vwap", S=15, T=30)
    runs = [
        ("ORB baseline v1 (3 MNQ)", [dict(ORB, m=dict(mode="base"))], "v1"),
        ("ORB v2 full", [dict(ORB, m=dict(mode="v2", add=10))], "v2"),
        ("ORB v2 probe+add only", [dict(ORB, m=dict(mode="v2", add=10, be=False, kill=False))], "v2"),
        ("ORB v2 probe+add+BE", [dict(ORB, m=dict(mode="v2", add=10, kill=False))], "v2"),
        ("ORB v2 probe+add+kill", [dict(ORB, m=dict(mode="v2", add=10, be=False))], "v2"),
        ("ORB 3 MNQ + BE + kill (no probe)", [dict(ORB, m=dict(mode="v2", probe=False))], "v2"),
        ("ORB v2 full, no blended-stop move", [dict(ORB, m=dict(mode="v2", add=10, blend=False))], "v2"),
        ("VWAP baseline v1 (3 MNQ)", [dict(VW, m=dict(mode="base"))], "v1"),
        ("VWAP v2 full", [dict(VW, m=dict(mode="v2", add=8))], "v2"),
        ("VWAP v2 full, no blended-stop move", [dict(VW, m=dict(mode="v2", add=8, blend=False))], "v2"),
        ("VWAP scale-out (2 @ +15, 1 @ +30)", [dict(VW, m=dict(mode="scaleout", kill=False))], "v2"),
        ("COMBINED v1 baseline", [dict(ORB, m=dict(mode="base")), dict(VW, m=dict(mode="base"))], "v1"),
        ("COMBINED v2 full", [dict(ORB, m=dict(mode="v2", add=10)), dict(VW, m=dict(mode="v2", add=8))], "v2"),
    ]
    for name, specs, rule in runs:
        t, days = backtest(raw, specs, lo, hi, fomc, rule)
        report(f"[{which}] {name}", t, days)
