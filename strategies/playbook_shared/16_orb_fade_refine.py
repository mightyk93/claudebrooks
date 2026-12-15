"""ORB fade v0.9 refinement (2026-12-15): Sharpe / drawdown search + stop placement. IN-SAMPLE ONLY.

Walk-forward: every variant is ranked on FIT = 2021-2022 only, then checked unchanged on TEST = 2023-2024.
Levers (kept small on purpose, per docs/mnq_sharpe_guideline.md):
  stop    "r15"   = v0.9 fixed 1.5R from entry (1R = 0.1 ATR)
          "swN"   = beyond the sweep extreme (highest high / lowest low from the first cross to the reclaim bar)
                    + N/100 ATR buffer; trade skipped if that stop is > 3R (too wide) from entry
  target  multiple of the actual stop distance (k x stop)
  be      None, or at +1x stop move the stop to +0.25x stop (scaled version of v0.9's 2R -> 0.5R on a 1.5R stop)
  sweep   min distance beyond the edge before a side arms (0 / 0.03 / 0.06 ATR)
  side    both / long only / short only
  size    risk-sized min(3, $175 / stop$) or always 1 MNQ
Everything else is v0.9 (range 09:30-10:10, 65% body limit, 15-min cancel, until 13:00, day rules, news, costs).
Diagnostic: how often the v0.9 1.5R stop sits INSIDE the sweep extreme (price already traded there before entry).
Usage: python strategies/playbook_shared/16_orb_fade_refine.py
"""
import hashlib, itertools, json, os, sys, datetime as dt
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from brooks.data.loader import load_ohlcv
import importlib.util
spec = importlib.util.spec_from_file_location("b15", os.path.join(os.path.dirname(__file__), "15_orb_fade_v09.py"))
B15 = importlib.util.module_from_spec(spec); spec.loader.exec_module(B15)
PV, TICK, COST = 2.0, 0.25, 1.20

V09 = dict(stop="r15", k=4 / 1.5, be=True, be_at=2 / 1.5, be_to=0.5 / 1.5, sweep=0.0, side=0, size="risk",
           range_end=610, sig_end=780, body_frac=0.65, cancel_min=15, risk=175.0, maxq=3, day_lock=-240.0, slip_ticks=1)


def prep_days(rth, atr, news, fomc, range_end=610):
    """Per-day arrays computed once and shared by every variant."""
    out = []; byday = {}
    for t in news: byday.setdefault(t.date(), []).append(t)
    for d, day in rth.groupby(rth.index.date):
        a = atr.get(d, np.nan)
        if not np.isfinite(a) or len(day) < 300: continue
        nws = byday.get(d, [])
        mins = (day.index.hour * 60 + day.index.minute).to_numpy()
        h, l, c = (day[k].to_numpy() for k in ("high", "low", "close"))
        rng = mins < range_end
        b5 = day.resample("5min", label="left", closed="left").agg(open=("open", "first"), high=("high", "max"),
                                                                     low=("low", "min"), close=("close", "last")).dropna()
        ts = day.index.asi8 // 10**9; nt = np.array([x.value // 10**9 for x in nws])
        blk = np.zeros(len(mins), bool); pre = np.zeros(len(mins), bool)
        for x in nt:
            blk |= np.abs(ts - x) <= 120; pre |= (x - ts >= 0) & (x - ts <= 120)
        out.append(dict(d=d, a=a, mins=mins, h=h, l=l, c=c, orH=h[rng].max(), orL=l[rng].min(),
                        flat=837 if d in fomc else 949, blk=blk, pre=pre,
                        b5m=(b5.index.hour * 60 + b5.index.minute).to_numpy(), b5o=b5.open.to_numpy(),
                        b5h=b5.high.to_numpy(), b5l=b5.low.to_numpy(), b5c=b5.close.to_numpy()))
    return out


def run(DAYS, P, diag=None):
    trades = []
    for D in DAYS:
        d, a, mins, h, l, c, orH, orL, flat = (D[k] for k in ("d", "a", "mins", "h", "l", "c", "orH", "orL", "flat"))
        R = 0.1 * a
        blk = lambda i: D["blk"][i]; pre = lambda i: D["pre"][i]
        b5m = D["b5m"]
        armed = {1: None, -1: None}; ext = {1: -np.inf, -1: np.inf}
        wins = losses = 0; pnl = 0.0; busy_until = -1
        for j in range(len(b5m)):
            bm = b5m[j]
            if bm < P["range_end"]: continue
            close_m = bm + 5
            if close_m > P["sig_end"]: break
            if wins >= 1 or losses >= 2 or pnl <= P["day_lock"]: break
            hi, lo, cl, op = D['b5h'][j], D['b5l'][j], D['b5c'][j], D['b5o'][j]
            if hi > orH + P["sweep"] * a and armed[1] is None: armed[1] = j
            if lo < orL - P["sweep"] * a and armed[-1] is None: armed[-1] = j
            if armed[1] is not None: ext[1] = max(ext[1], hi)
            if armed[-1] is not None: ext[-1] = min(ext[-1], lo)
            inside = orL < cl < orH
            sig = None
            for side in (1, -1):
                if armed[side] is not None and inside:
                    sig = side if sig is None else 0
            if not sig: continue
            sweep_ext = ext[sig]
            for side in (1, -1):
                if armed[side] is not None: armed[side] = None; ext[side] = -np.inf if side == 1 else np.inf
            if close_m <= busy_until: continue
            dirn = -sig
            if P["side"] and dirn != P["side"]: continue
            ent = round((cl - dirn * P["body_frac"] * abs(op - cl)) / TICK) * TICK
            if P["stop"] == "r15":
                sd = 1.5 * R
            else:
                buf = int(P["stop"][2:]) / 100 * a
                sd = (sweep_ext + buf - ent) * (-dirn)       # distance from entry to beyond-extreme stop
                sd = np.ceil(sd / TICK) * TICK
                if sd < 0.5 * R or sd > 3.0 * R: continue    # entry beyond the extreme, or stop too wide
            if diag is not None:
                diag.append(dict(inside=(ent - dirn * 1.5 * R - sweep_ext) * dirn > 0))
            q = int(min(1 if P["size"] == "one" else P["maxq"], np.floor(P["risk"] / (sd * PV))))   # never above $risk
            if q < 1: continue
            stop = ent - dirn * sd
            tgt = ent + dirn * (P["tgt_r"] * R if P.get("tgt_r") else P["k"] * sd)      # tgt_r: target in R (v0.10)
            if P.get("tgt_rng"):                         # v0.11: level tgt_rng of the way across the range from the broken edge
                w = orH - orL
                tgt = round(((orH - P["tgt_rng"] * w) if dirn < 0 else (orL + P["tgt_rng"] * w)) / TICK) * TICK
                if (tgt - ent) * dirn < TICK: continue    # entry already at/through the target
            be_trig = P["be_at_r"] * R if P.get("tgt_r") else P["be_at"] * sd
            be_new = P["be_to_r"] * R if P.get("tgt_r") else P["be_to"] * sd
            i0 = int(np.searchsorted(mins, close_m)); fill = None
            for i in range(i0, min(len(mins), i0 + P["cancel_min"])):
                if mins[i] >= flat: break
                if (dirn < 0 and l[i] <= tgt) or (dirn > 0 and h[i] >= tgt): break
                if ((h[i] >= ent + TICK) if dirn < 0 else (l[i] <= ent - TICK)) and not blk(i): fill = i; break
            if fill is None: continue
            slip = P["slip_ticks"] * TICK; st = stop; exit_px = None; why = None; be = False
            for i in range(fill, len(mins)):
                if mins[i] >= flat or pre(i):
                    exit_px, why = c[i] - dirn * slip, "flat"; break
                if (h[i] >= st) if dirn < 0 else (l[i] <= st):
                    exit_px, why = st - dirn * slip, ("be" if be else "stop"); break
                if i == fill: continue
                if (l[i] <= tgt - TICK) if dirn < 0 else (h[i] >= tgt + TICK):
                    exit_px, why = tgt, "target"; break
                if P["be"] and not be and ((dirn < 0 and l[i] <= ent - be_trig) or (dirn > 0 and h[i] >= ent + be_trig)):
                    st = ent + dirn * be_new; be = True
            if exit_px is None: exit_px, why = c[-1] - dirn * slip, "flat"
            usd = q * ((exit_px - ent) * dirn * PV - COST)
            pnl += usd; wins += usd > 0; losses += usd <= 0; busy_until = mins[i] + 1
            trades.append(dict(date=d, side=dirn, q=q, sd=sd, usd=usd, why=why))
    return pd.DataFrame(trades)


def stats(t, days):
    if not len(t): return dict(n=0, per_yr=0, sharpe=None, dd=0, per_day=0)
    t = t[t.date.isin(set(days))]
    usd = t.usd.to_numpy(); eq = np.r_[0, usd.cumsum()]
    daily = t.groupby("date").usd.sum().reindex(days, fill_value=0.0)
    sd = daily.std()
    return dict(n=len(t), per_yr=round(len(t) / len(days) * 252), win=round((usd > 0).mean(), 3),
                per_day=round(usd.sum() / len(days), 2), total=round(usd.sum()),
                sharpe=round(daily.mean() / sd * np.sqrt(252), 2) if sd else None,
                dd=round((eq - np.maximum.accumulate(eq)).min()), worst=round(usd.min()) if len(usd) else 0)


def _one(ch):
    P = dict(V09, **ch, be_at=1.0, be_to=0.25)
    tt = run(_D, P)
    return dict(**ch, FIT=stats(tt, _fit), TEST=stats(tt, _test), ALL=stats(tt, _days))


V10_STOP_ONLY = dict(V09, stop="sw2", tgt_r=4.0, be=True, be_at_r=2.0, be_to_r=0.5)   # tested, rejected: worse
V10 = dict(V09, stop="sw2", k=1.5, be=False, sweep=0.06, side=0, size="one")   # adopted v0.10 (user, 2026-12-15)
V11_TP80 = dict(V10, range_end=600, tgt_rng=0.8)   # user proposal 2026-12-15: range 09:30-10:00 + TP 80% across range; tested, worse
V11 = dict(V10, range_end=600)   # adopted v0.11 (user, 2026-12-15): range 09:30-10:00, rest v0.10 (call prep_days(..., range_end=600))
GRID = dict(stop=["r15", "sw2", "sw5"], k=[1.5, 2.0, 3.0], be=[False, True], sweep=[0.0, 0.03, 0.06],
            side=[0, 1, -1], size=["risk", "one"])
rth, atr = B15.prep(load_ohlcv("data/in_sample/mnq_1m.parquet")); _news, _fomc = B15.news_times()
_D = prep_days(rth, atr, _news, _fomc)
_days = sorted(d for d in set(rth.index.date) if np.isfinite(atr.get(d, np.nan)))   # same universe as 15_
_fit = [d for d in _days if d.year <= 2022]; _test = [d for d in _days if d.year >= 2023]

if __name__ == "__main__":
    from multiprocessing import Pool
    diag = []; t = run(_D, V09, diag)
    print("v0.9:", "ALL", stats(t, _days), "FIT", stats(t, _fit), "TEST", stats(t, _test), flush=True)
    print(f"v0.9 stop inside the sweep extreme on {np.mean([x['inside'] for x in diag]):.0%} of {len(diag)} setups", flush=True)
    combos = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]
    with Pool(4) as pool: rows = pool.map(_one, combos)
    ok = [r for r in rows if r["FIT"]["n"] and r["FIT"]["per_yr"] >= 40 and r["FIT"]["sharpe"] is not None]
    ok.sort(key=lambda r: -r["FIT"]["sharpe"])
    print(f"{len(rows)} variants; top 10 by FIT Sharpe (>= 40 trades/yr):")
    for r in ok[:10]:
        print({k: r[k] for k in GRID}, "| FIT", r["FIT"], "| TEST", r["TEST"], "| ALL dd", r["ALL"]["dd"], "sh", r["ALL"]["sharpe"], "n", r["ALL"]["n"])
    rob = [r for r in ok if r["TEST"]["sharpe"] is not None and r["TEST"]["per_yr"] >= 40]
    rob.sort(key=lambda r: -min(r["FIT"]["sharpe"], r["TEST"]["sharpe"]))
    print("top 15 by the WEAKER half's Sharpe (robustness):")
    for r in rob[:15]:
        print({k: r[k] for k in GRID}, "| FIT", r["FIT"], "| TEST", r["TEST"], "| ALL dd", r["ALL"]["dd"], "sh", r["ALL"]["sharpe"], "n", r["ALL"]["n"])
    h = hashlib.sha1(json.dumps([V09, GRID], sort_keys=True).encode()).hexdigest()[:10]
    os.makedirs("reports", exist_ok=True)
    with open(f"reports/orb_fade_refine_{h}.json", "w") as f:
        json.dump(dict(hash=h, base=V09, grid=GRID, split="in_sample (fit 2021-22, test 2023-24)", rows=rows), f, default=str)
    print("config", h)
