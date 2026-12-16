"""Midday consolidation breakout (user idea 2026-12-16, from a cockpit chart). IN-SAMPLE research; not a rule yet.

Idea (user): trend day; price consolidates 11:00-12:00 ET (catalyst), often around the opening-range edge; after 12:00
a 5m close above / below the consolidation is the trigger; target the daily ATR level.
Coded as (exact numbers = *my guess*, ranked walk-forward: fit 2021-22, test 2023-24):
  OR        high/low of 09:30-10:00 (rules v0.11 range)
  Box       high/low of the 1m bars 11:00-11:59 (closed by 12:00). Valid if width <= w x ATR(14 RTH).
  Location  none  : either side
            trend : long only if the 12:00 close is above the OR high; short only if below the OR low
            edge  : long only if the box low is within 0.10 ATR of the OR high (either side of it) and the 12:00 close
                    is above the OR high; short mirror (the user's chart: holding just above the OR high)
  Trigger   first 5m bar from 12:00 whose close is above the box high (long) or below the box low (short), closing by
            sig_end. One trade per day.
  Entry     market at the next 1m open (+1 tick slippage).
  Stop      box: 1 tick beyond the far side of the box; mid: the box midpoint.
  Target    atr : session low so far + ATR (long) / session high so far - ATR (short); skip if that is < 1x stop away
            k   : k x stop distance
  Size      1 MNQ; skip if the stop costs > $175.  Flat 15:49 (FOMC: no entry after 13:30, flat 13:57); news exit T-2.
Costs $1.20 RT, 1 tick slip on market entry and stop exits.
Usage: python strategies/playbook_shared/17_midday_consolidation.py [validation-candidate]
"""
import hashlib, itertools, json, os, sys
import numpy as np
import pandas as pd
import importlib.util
from brooks.data.loader import load_ohlcv

spec = importlib.util.spec_from_file_location("b15", os.path.join(os.path.dirname(__file__), "15_orb_fade_v09.py"))
B15 = importlib.util.module_from_spec(spec); spec.loader.exec_module(B15)
PV, TICK, COST = 2.0, 0.25, 1.20
BASE = dict(w=0.15, loc="edge", stop="box", tgt="atr", k=None, sig_end=840, risk=175.0, slip_ticks=1, or_end=600,
            box=(660, 720), edge_atr=0.10)


def prep_days(rth, atr, news, fomc):
    out = []; byday = {}
    for t in news: byday.setdefault(t.date(), []).append(t)
    for d, day in rth.groupby(rth.index.date):
        a = atr.get(d, np.nan)
        if not np.isfinite(a) or len(day) < 300: continue
        mins = (day.index.hour * 60 + day.index.minute).to_numpy()
        ts = day.index.asi8 // 10**9; nt = [x.value // 10**9 for x in byday.get(d, [])]
        blk = np.zeros(len(mins), bool); pre = np.zeros(len(mins), bool)
        for x in nt:
            blk |= np.abs(ts - x) <= 120; pre |= (x - ts >= 0) & (x - ts <= 120)
        out.append(dict(d=d, a=a, mins=mins, o=day.open.to_numpy(), h=day.high.to_numpy(), l=day.low.to_numpy(),
                        c=day.close.to_numpy(), blk=blk, pre=pre, fomc=d in fomc))
    return out


def run(DAYS, P):
    tr = []
    for D in DAYS:
        a, mins, o, h, l, c = (D[k] for k in ("a", "mins", "o", "h", "l", "c"))
        orm = mins < P["or_end"]; ORH, ORL = h[orm].max(), l[orm].min()
        bm = (mins >= P["box"][0]) & (mins < P["box"][1])
        if bm.sum() < 50: continue
        BH, BL = h[bm].max(), l[bm].min()
        if BH - BL > P["w"] * a: continue
        c12 = c[np.where(mins < P["box"][1])[0][-1]]
        allow = {1: True, -1: True}
        if P["loc"] in ("trend", "edge"):
            allow = {1: c12 > ORH, -1: c12 < ORL}
        if P["loc"] == "edge":
            allow = {1: allow[1] and abs(BL - ORH) <= P["edge_atr"] * a, -1: allow[-1] and abs(BH - ORL) <= P["edge_atr"] * a}
        if not (allow[1] or allow[-1]): continue
        flat = 837 if D["fomc"] else 949
        last_entry = min(P["sig_end"], 810 if D["fomc"] else 10**9)
        # 5m closes from 12:00: bar [m, m+5) closes at m+5; decide at its close, enter next 1m open
        for m5 in range(P["box"][1], P["sig_end"], 5):
            idx = np.where((mins >= m5) & (mins < m5 + 5))[0]
            if len(idx) == 0: continue
            close_m, cl = m5 + 5, c[idx[-1]]
            side = 1 if cl > BH else -1 if cl < BL else 0
            if not side: continue
            if not allow[side] or close_m > last_entry: break        # first close outside decides the day
            i0 = int(np.searchsorted(mins, close_m))
            if i0 >= len(mins) or mins[i0] >= flat or D["blk"][i0]: break
            slip = P["slip_ticks"] * TICK
            ent = o[i0] + side * slip
            stop = (BL - TICK) if side > 0 else (BH + TICK)
            if P["stop"] == "mid": stop = round((BH + BL) / 2 / TICK) * TICK
            sd = (ent - stop) * side
            if sd <= 0 or sd * PV > P["risk"]: break
            if P["tgt"] == "atr":
                lo, hi = l[:i0].min(), h[:i0].max()
                tgt = round(((lo + a) if side > 0 else (hi - a)) / TICK) * TICK
                if (tgt - ent) * side < sd: break
            else:
                tgt = ent + side * P["k"] * sd
            px = why = None
            for i in range(i0, len(mins)):
                if mins[i] >= flat or D["pre"][i]: px, why = c[i] - side * slip, "flat"; break
                if (l[i] <= stop) if side > 0 else (h[i] >= stop): px, why = stop - side * slip, "stop"; break
                if (h[i] >= tgt + TICK) if side > 0 else (l[i] <= tgt - TICK): px, why = tgt, "target"; break
            if px is None: px, why = c[-1] - side * slip, "flat"
            tr.append(dict(date=D["d"], side=side, usd=(px - ent) * side * PV - COST, r=(px - ent) * side / sd, why=why, sd=sd))
            break
    return pd.DataFrame(tr)


def stats(t, days):
    if not len(t): return dict(n=0, per_yr=0, sharpe=None, dd=0, per_day=0, win=None)
    t = t[t.date.isin(set(days))]
    usd = t.usd.to_numpy(); eq = np.r_[0, usd.cumsum()]
    daily = t.groupby("date").usd.sum().reindex(days, fill_value=0.0); sd = daily.std()
    return dict(n=len(t), per_yr=round(len(t) / len(days) * 252), win=round(float((usd > 0).mean()), 3),
                per_day=round(usd.sum() / len(days), 2), sharpe=round(float(daily.mean() / sd * np.sqrt(252)), 2) if sd else None,
                dd=round(float((eq - np.maximum.accumulate(eq)).min())), avg_r=round(float(t.r.mean()), 3))


def load(split):
    rth, atr = B15.prep(load_ohlcv(f"data/{split}/mnq_1m.parquet")); news, fomc = B15.news_times()
    days = sorted(d for d in set(rth.index.date) if np.isfinite(atr.get(d, np.nan)))
    return prep_days(rth, atr, news, fomc), days


GRID = dict(w=[0.10, 0.15, 0.20], loc=["none", "trend", "edge"], stop=["box", "mid"], tgt=["atr", 1.5, 2.0], sig_end=[840, 900])

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "validation-candidate":
        cand = json.loads(sys.argv[2]); D, days = load("validation"); P = dict(BASE, **cand)
        t = run(D, P); print("VALIDATION", cand, stats(t, days)); sys.exit()
    D, days = load("in_sample"); fit = [d for d in days if d.year <= 2022]; test = [d for d in days if d.year >= 2023]
    rows = []
    for v in itertools.product(*GRID.values()):
        ch = dict(zip(GRID, v)); P = dict(BASE, **ch)
        if isinstance(ch["tgt"], float): P.update(tgt="k", k=ch["tgt"])
        t = run(D, P); rows.append(dict(**ch, FIT=stats(t, fit), TEST=stats(t, test), ALL=stats(t, days)))
    ok = [r for r in rows if r["FIT"]["n"] >= 30 and r["TEST"]["n"] >= 30 and r["FIT"]["sharpe"] is not None and r["TEST"]["sharpe"] is not None]
    print(f"{len(rows)} variants, {len(ok)} with >= 30 trades in each half (~15/yr)")
    print("top 12 by the weaker half's Sharpe:")
    for r in sorted(ok, key=lambda r: -min(r["FIT"]["sharpe"], r["TEST"]["sharpe"]))[:12]:
        print({k: r[k] for k in GRID}, "| FIT", r["FIT"], "| TEST", r["TEST"], "| ALL", r["ALL"])
    print("the user's literal version (edge, box stop, ATR target, until 14:00) by box width:")
    for r in rows:
        if r["loc"] == "edge" and r["stop"] == "box" and r["tgt"] == "atr" and r["sig_end"] == 840:
            print(" w", r["w"], "| ALL", r["ALL"], "| FIT sh", r["FIT"]["sharpe"], "TEST sh", r["TEST"]["sharpe"])
    h = hashlib.sha1(json.dumps([BASE, GRID], sort_keys=True).encode()).hexdigest()[:10]
    os.makedirs("reports", exist_ok=True)
    json.dump(dict(hash=h, base=BASE, grid=GRID, split="in_sample (fit 2021-22, test 2023-24)", rows=rows),
              open(f"reports/midday_consolidation_{h}.json", "w"), default=str)
    print("config", h)
