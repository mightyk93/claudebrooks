"""Drat A (Heikin-Ashi doji reversal) -- Sharpe refinement per docs/mnq_sharpe_guideline.md.

RESEARCH ONLY. No rule, params.yaml or rulebook change. data/holdout/ is never read.

Run:  python strategies/drat_a_ha_doji_reversal/refine_sharpe/refine_sharpe.py
Writes refine_sharpe_results.json (aggregates only) next to this file.

Engine = a parameterised copy of strategies/drat_trama_shared/08_trama_feasibility.py setup_a / run_trade /
evaluate (same HA, TRAMA, prep, mirror imported from 08; same daily limits and $125 sizing). With default
parameters it must reproduce strategy_metrics.run_drat_a exactly (asserted below).

Metric conventions: Sharpe = mean/std of DAILY net $ P&L (1 trading account, $125 risk/trade sizing) over the
uniform RTH day universe incl. zero days, x sqrt(252), Rf = 0 (P&L in $, not % returns).
Sortino = mean / downside deviation (sqrt(mean(min(daily,0)^2))) x sqrt(252).
Calmar = mean daily $ x 252 / |max drawdown of daily equity|.
Costs: $1.20 RT per micro, 1 tick slippage on stop-order fills (entry + stop exit); stress = 2 ticks.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))


def _load(path, name):
    if name in sys.modules:
        return sys.modules[name]
    d = str((ROOT / path).parent)
    if d not in sys.path:
        sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


import os  # noqa: E402
os.chdir(ROOT)
SM = _load("strategies/_cross_strategy/metrics/strategy_metrics.py", "strategy_metrics")
D08 = SM.D08
from brooks.data.loader import resample  # noqa: E402

ET, TICK, PV, COMM = "America/New_York", 0.25, 2.0, 1.20
YEARS = [2021, 2022, 2023, 2024]

# ----------------------------------------------------------------------------- news days
_news = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
NEWS_DAYS = {pd.Timestamp(x).tz_convert(ET).date() for x, e in zip(_news.ts, _news.event)
             if e in ("FOMC", "FOMC_MINUTES", "CPI", "NFP")}


# ----------------------------------------------------------------------------- daily (past-only) features
def daily_features(raw):
    """Per trading date D: values known at D's open, i.e. computed from days < D only."""
    et = raw.index.tz_convert(ET)
    td = (et + pd.Timedelta(hours=6)).date
    g = raw.groupby(td)
    dly = pd.DataFrame({"h": g.high.max(), "l": g.low.min(), "c": g.close.last()})
    dly = dly[[d.weekday() < 5 for d in dly.index]]
    pc = dly.c.shift(1)
    tr = pd.concat([dly.h - dly.l, (dly.h - pc).abs(), (dly.l - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14, min_periods=5).mean()
    pct = atr.rolling(252, min_periods=20).apply(lambda x: (x[:-1] < x[-1]).mean() if len(x) > 1 else np.nan, raw=True)
    out = pd.DataFrame(index=dly.index)
    out["atr_prev"] = atr.shift(1)
    out["atr_pct_prev"] = pct.shift(1)
    for n in (18, 20, 22):
        ema = dly.c.ewm(span=n, adjust=False).mean()
        out[f"trend{n}"] = np.sign(dly.c - ema).shift(1)        # +1: prior close above prior EMA
    return out


# ----------------------------------------------------------------------------- data per timeframe/side
class Data:
    def __init__(self, raw_for_ind, tf, lo, hi):
        df = raw_for_ind if tf == "1min" else resample(raw_for_ind, tf)
        d = D08.prep(df)
        self.d = d
        self.lo, self.hi = lo, hi
        self.sides = {}
        for side, dd in ((1, d), (-1, D08.mirror(d))):
            ho, hh, hl, hc = D08.heikin(dd["o"], dd["h"], dd["l"], dd["c"])
            tr = [D08.trama(dd["c"], n) for n in (20, 50, 200)]
            self.sides[side] = dict(dd=dd, ho=ho, hh=hh, hl=hl, hc=hc, tr=tr)
        feats = daily_features(raw_for_ind)
        td = pd.Index(d["tdate"])
        self.atr_prev = feats.atr_prev.reindex(td).to_numpy()
        self.atr_pct = feats.atr_pct_prev.reindex(td).to_numpy()
        self.trend = {n: feats[f"trend{n}"].reindex(td).to_numpy() for n in (18, 20, 22)}
        self.news = np.array([x in NEWS_DAYS for x in d["tdate"]])
        rth = (d["mins"] >= 570) & (d["mins"] < 960)
        self.inwin = np.array([lo <= x <= hi for x in d["tdate"]])


BASE = dict(start=9 * 60 + 35, end=15 * 60, flat=15 * 60 + 50, doji=0.15, prior=3, stop_mult=1.0,
            target="trama", min_rr=None, min_risk_atr=None, news=False, vol=None, trend=None, t200=False,
            slip=1)


def run_trade(dd, i, entry, stop, target, target_r, flat, slip):
    """08 run_trade (long, stop entry) with slippage in ticks and optional R-multiple target."""
    o, h, l, c = dd["o"], dd["h"], dd["l"], dd["c"]
    if h[i] < entry:
        return None
    fill = max(entry, o[i]) + slip * TICK
    risk = fill - stop
    if target_r is not None:
        target = fill + target_r * risk
    if risk <= 0 or target <= fill:
        return None
    j, n, td = i, len(o), dd["tdate"]
    while True:
        if l[j] <= stop:
            return min(stop, o[j]) - slip * TICK - fill, risk, j
        if h[j] > target:
            return target - fill, risk, j
        nxt = j + 1
        if nxt >= n or td[nxt] != td[i] or dd["mins"][nxt] >= flat:
            return c[j] - fill, risk, j
        j = nxt


def signals(D, side, p):
    s = D.sides[side]
    dd, ho, hh, hl, hc = s["dd"], s["ho"], s["hh"], s["hl"], s["hc"]
    body, rng = np.abs(hc - ho), hh - hl
    doji = (rng > 0) & (body <= p["doji"] * rng)
    prior = pd.Series((hc < ho).astype(int)).shift(1).rolling(4).sum().to_numpy() >= p["prior"]
    m = doji & prior & (dd["mins"] >= p["start"]) & (dd["mins"] < p["end"]) & D.inwin
    if p["news"]:
        m &= ~D.news
    if p["vol"] is not None:
        lo, hi = p["vol"]
        with np.errstate(invalid="ignore"):
            m &= (D.atr_pct >= lo) & (D.atr_pct <= hi)
    if p["trend"] is not None:
        m &= D.trend[p["trend"]] == side          # longs only after an up prior-day close vs EMA, shorts mirrored
    if p["t200"]:
        m &= dd["c"] > s["tr"][2]                  # mirrored data: short only below TRAMA200
    return np.where(m)[0]


def setup(D, side, p):
    s = D.sides[side]
    dd, hh, hl, tr = s["dd"], s["hh"], s["hl"], s["tr"]
    out = []
    n = len(dd["o"])
    for i in signals(D, side, p):
        if i + 1 >= n or dd["tdate"][i + 1] != dd["tdate"][i]:
            continue
        entry = hh[i] + TICK
        stop = entry - p["stop_mult"] * (entry - (hl[i] - 2 * TICK))
        target, target_r = None, None
        if p["target"] == "trama":
            if p["min_rr"] is None:
                cands = [x[i] for x in tr if x[i] > entry + TICK]
            else:
                cands = [x[i] for x in tr if x[i] - entry >= p["min_rr"] * (entry - stop)]
            if not cands:
                continue
            target = min(cands)
        else:
            target_r = float(p["target"])
        if p["min_risk_atr"] is not None:
            a = D.atr_prev[i]
            if not np.isfinite(a) or (entry - stop) < p["min_risk_atr"] * a:
                continue
        r = run_trade(dd, i + 1, entry, stop, target, target_r, p["flat"], p["slip"])
        if r:
            out.append((i, *r))
    return out


def trades(D, p):
    rows = []
    for side in (1, -1):
        dd = D.sides[side]["dd"]
        for i, pnl, risk, j in setup(D, side, p):
            rows.append(dict(i=i, j=j, side=side, pnl=pnl, risk=risk, date=dd["tdate"][i]))
    if not rows:
        return pd.DataFrame(columns=["date", "usd", "side", "r_net"])
    t = pd.DataFrame(rows).sort_values("i")
    keep, last_j, day, n, losses = [], -1, None, 0, 0          # verbatim 08 evaluate() daily limits
    for r in t.itertuples():
        if r.date != day:
            day, n, losses = r.date, 0, 0
        if r.i <= last_j or n >= 2 or losses >= 2:
            continue
        keep.append(r.Index); last_j = r.j; n += 1; losses += r.pnl <= 0
    t = t.loc[keep].copy()
    t["qty"] = np.minimum(30, np.floor(125 / ((t.risk + 0.5) * PV)))
    t = t[t.qty >= 1]
    t["usd"] = t.qty * (t.pnl * PV - COMM)
    t["r_net"] = (t.pnl * PV - COMM) / (t.risk * PV)
    return t[["date", "usd", "side", "r_net"]].reset_index(drop=True)


# ----------------------------------------------------------------------------- metrics
def gm(t, days):
    """Guideline metrics on a trade list restricted to `days` (list of dates)."""
    dset = set(days)
    t = t[t.date.isin(dset)]
    usd = t.usd.to_numpy(float)
    n = len(usd)
    daily = t.groupby("date").usd.sum().reindex(sorted(dset), fill_value=0.0)
    mu, sd = daily.mean(), daily.std(ddof=1)
    dsd = np.sqrt(np.mean(np.minimum(daily.to_numpy(), 0) ** 2))
    eq = np.r_[0.0, daily.cumsum().to_numpy()]
    mdd = float((eq - np.maximum.accumulate(eq)).min())
    gl = -usd[usd < 0].sum()
    wins, losses = usd[usd > 0], usd[usd <= 0]
    yrs = len(days) / 252.0
    return dict(
        trades=n, days=len(days), trades_per_year=round(n / yrs, 1),
        sharpe=round(float(mu / sd * np.sqrt(252)), 3) if sd > 0 else None,
        sortino=round(float(mu / dsd * np.sqrt(252)), 3) if dsd > 0 else None,
        calmar=round(float(mu * 252 / abs(mdd)), 3) if mdd < 0 else None,
        pf=round(float(wins.sum() / gl), 3) if gl > 0 else None,
        win_rate=round(float((usd > 0).mean()), 4) if n else None,
        avg_usd=round(float(usd.mean()), 2) if n else None,
        rr=round(float(wins.mean() / abs(losses.mean())), 3) if len(wins) and len(losses) and losses.mean() else None,
        total_usd=round(float(usd.sum()), 2), max_dd_usd=round(mdd, 2),
        avg_r=round(float(t.r_net.mean()), 4) if n else None,
    )


DAYS_IS = SM.DAYS["in_sample"]
DAYS_VA = SM.DAYS["validation"]
DAYS_Y = {y: [d for d in DAYS_IS if d.year == y] for y in YEARS}


def days_of(*ys):
    return [d for d in DAYS_IS if d.year in ys]


def per_year(t):
    return {str(y): gm(t, DAYS_Y[y]) for y in YEARS}


# ----------------------------------------------------------------------------- pre-registered grid (48 configs)
def build_grid():
    g = []
    for tf in ("1min", "5min"):
        def add(name, **kw):
            g.append(dict(name=f"{tf[:-3]}m {name}", tf=tf, **kw))
        add("baseline")
        add("win 10:00-15:00", start=600)
        add("win 09:35-11:30", end=690)
        add("win 10:00-12:00", start=600, end=720)
        add("news", news=True)
        add("vol pct>=0.33", vol=(0.33, 1.0))
        add("vol pct<=0.67", vol=(0.0, 0.67))
        add("trend EMA20", trend=20)
        add("TRAMA200", t200=True)
        add("target trama min 1R", min_rr=1.0)
        add("target 1R", target=1.0)
        add("target 1.5R", target=1.5)
        add("min risk 0.02 ATR", min_risk_atr=0.02)
        add("min risk 0.04 ATR", min_risk_atr=0.04)
        add("news+trend", news=True, trend=20)
        add("news+TRAMA200", news=True, t200=True)
        add("news+trend+minrisk.02", news=True, trend=20, min_risk_atr=0.02)
        add("news+TRAMA200+minrisk.02", news=True, t200=True, min_risk_atr=0.02)
        add("news+trend+1.5R", news=True, trend=20, target=1.5)
        add("news+TRAMA200+minRR1", news=True, t200=True, min_rr=1.0)
        add("news+trend+TRAMA200+minrisk.04", news=True, trend=20, t200=True, min_risk_atr=0.04)
        add("10-15+news+trend+minrisk.02", start=600, news=True, trend=20, min_risk_atr=0.02)
        add("news+vol>=.33+trend", news=True, vol=(0.33, 1.0), trend=20)
        add("10-15+news+vol>=.33+trend+TRAMA200+minrisk.02", start=600, news=True, vol=(0.33, 1.0),
            trend=20, t200=True, min_risk_atr=0.02)
    return g


def cfg_params(c, **over):
    p = dict(BASE)
    p.update({k: v for k, v in c.items() if k in BASE})
    p.update(over)
    return p


def main():
    t0 = time.time()
    IS = SM.IS
    print("Preparing in-sample data (1m, 5m) ...", flush=True)
    DATA = {tf: Data(SM.RAW["in_sample"], tf, *IS) for tf in ("1min", "5min")}
    print(f"  done in {time.time() - t0:.0f}s", flush=True)

    # --- reproduction check vs strategy_metrics.run_drat_a
    ref, _ = SM.run_drat_a("in_sample")
    mine = trades(DATA["1min"], dict(BASE))
    assert len(ref) == len(mine) and np.allclose(ref.usd.to_numpy(), mine.usd.to_numpy()), "baseline mismatch"
    print(f"Reproduction OK: {len(mine)} trades, total ${mine.usd.sum():,.0f} (== run_drat_a)")

    res = {"strategy": "drat_a", "notes": {
        "sharpe": "daily net $ P&L incl. zero days over the uniform RTH day universe (strategy_metrics.DAYS), "
                  "mean/std*sqrt(252), Rf=0, P&L in $ with $125-risk sizing (max 30 MNQ)",
        "sortino": "mean / sqrt(mean(min(daily,0)^2)) * sqrt(252)",
        "calmar": "mean daily $ * 252 / |max DD of daily equity|",
        "costs": "$1.20 RT per micro + 1 tick slippage per stop-order fill (entry and stop exit); stress = 2 ticks",
        "news_days": "FOMC, FOMC minutes, CPI, NFP dates (ET) from config/news_calendar.csv",
        "vol": "prior-day ATR14 (daily, 18:00 roll) percentile within trailing 252 days, past-only",
        "trend": "prior-day close vs prior-day daily EMA20: longs only if above, shorts only if below",
        "t200": "longs only if signal-bar close > TRAMA200 (same timeframe); shorts mirrored",
        "min_risk_atr": "skip if stop distance < k * prior-day ATR14 (commission-drag motivation, guideline 4A)",
        "reproduction": "default params reproduce strategy_metrics.run_drat_a trade-for-trade",
    }}

    # --- 1. baseline
    base_t = mine
    base_s = trades(DATA["1min"], dict(BASE, slip=2))
    res["baseline"] = {"config": "1m, BASE (= README row A / strategy_metrics drat_a)",
                       "in_sample": gm(base_t, DAYS_IS), "in_sample_slip2": gm(base_s, DAYS_IS),
                       "per_year": per_year(base_t)}
    b = res["baseline"]["in_sample"]
    print("\n== BASELINE (in-sample 2021-2024) ==")
    print(json.dumps(b))
    print("stress slip x2:", json.dumps(res["baseline"]["in_sample_slip2"]))

    # --- 2. grid
    grid = build_grid()
    assert len(grid) <= 60
    print(f"\n== GRID: {len(grid)} pre-registered configs ==")
    log, TR = [], {}
    for k, c in enumerate(grid):
        p = cfg_params(c)
        t = trades(DATA[c["tf"]], p)
        TR[c["name"]] = t
        py = per_year(t)
        row = dict(id=k, name=c["name"], tf=c["tf"], params={kk: p[kk] for kk in BASE},
                   in_sample=gm(t, DAYS_IS), fit_2021_22=gm(t, days_of(2021, 2022)),
                   fit_2022_23=gm(t, days_of(2022, 2023)),
                   sharpe_by_year={y: py[y]["sharpe"] for y in py},
                   trades_by_year={y: py[y]["trades"] for y in py})
        log.append(row)
        s = row["in_sample"]
        print(f"{k:2d} {c['name']:<52s} n={s['trades']:5d} tpy={s['trades_per_year']:6.0f} "
              f"Sh={s['sharpe']!s:>7} PF={s['pf']!s:>6} win={s['win_rate']} "
              f"fit21-22={row['fit_2021_22']['sharpe']!s:>7} byyear={row['sharpe_by_year']}", flush=True)
    res["grid_size"] = len(grid)
    res["grid_log"] = log

    # --- 3. walk-forward selection
    def eligible(row, ys):
        return all(row["trades_by_year"][str(y)] >= 100 for y in ys)

    def pick(key, ys):
        el = [r for r in log if eligible(r, ys) and r[key]["sharpe"] is not None]
        return max(el, key=lambda r: r[key]["sharpe"])

    a = pick("fit_2021_22", (2021, 2022))
    r2 = pick("fit_2022_23", (2022, 2023))
    wf = {
        "anchored": {"chosen": a["name"], "fit_2021_22_sharpe": a["fit_2021_22"]["sharpe"],
                     "test_2023": gm(TR[a["name"]], DAYS_Y[2023]), "test_2024": gm(TR[a["name"]], DAYS_Y[2024])},
        "rolling": [
            {"fit": "2021-22", "chosen": a["name"], "fit_sharpe": a["fit_2021_22"]["sharpe"],
             "test": "2023", "test_metrics": gm(TR[a["name"]], DAYS_Y[2023])},
            {"fit": "2022-23", "chosen": r2["name"], "fit_sharpe": r2["fit_2022_23"]["sharpe"],
             "test": "2024", "test_metrics": gm(TR[r2["name"]], DAYS_Y[2024])},
        ],
    }
    an = wf["anchored"]
    wf["anchored"]["test_sharpe_mean"] = round(np.mean([an["test_2023"]["sharpe"], an["test_2024"]["sharpe"]]), 3)
    wf["rolling_test_sharpe_mean"] = round(np.mean([x["test_metrics"]["sharpe"] for x in wf["rolling"]]), 3)
    wf["min_trades_rule"] = ">= 100 trades in every fit year"
    res["walk_forward"] = wf
    print("\n== WALK-FORWARD ==")
    print(f"anchored: chosen on 2021-22 = '{a['name']}' (fit Sh {a['fit_2021_22']['sharpe']}) -> "
          f"2023 Sh {an['test_2023']['sharpe']} ({an['test_2023']['trades']} tr), "
          f"2024 Sh {an['test_2024']['sharpe']} ({an['test_2024']['trades']} tr); mean {an['test_sharpe_mean']}")
    print(f"rolling: fit 2022-23 -> '{r2['name']}' (fit Sh {r2['fit_2022_23']['sharpe']}) -> 2024 Sh "
          f"{wf['rolling'][1]['test_metrics']['sharpe']}; rolling test mean {wf['rolling_test_sharpe_mean']}")

    # --- 4. robustness on the chosen candidate (anchored pick)
    chosen = next(c for c in grid if c["name"] == a["name"])
    cp = cfg_params(chosen)
    D = DATA[chosen["tf"]]
    ct = TR[a["name"]]
    rob = {"chosen": a["name"], "params": {k: cp[k] for k in BASE}, "in_sample": gm(ct, DAYS_IS),
           "per_year": per_year(ct),
           "slip2": gm(trades(D, dict(cp, slip=2)), DAYS_IS),
           "long": gm(ct[ct.side == 1], DAYS_IS), "short": gm(ct[ct.side == -1], DAYS_IS), "nudges": {}}
    nudges = {"doji -10%": dict(doji=cp["doji"] * 0.9), "doji +10%": dict(doji=cp["doji"] * 1.1),
              "stop -10%": dict(stop_mult=0.9), "stop +10%": dict(stop_mult=1.1)}
    if cp["target"] != "trama":
        nudges.update({"target -10%": dict(target=cp["target"] * 0.9), "target +10%": dict(target=cp["target"] * 1.1)})
    if cp["min_rr"] is not None:
        nudges.update({"minRR -10%": dict(min_rr=cp["min_rr"] * 0.9), "minRR +10%": dict(min_rr=cp["min_rr"] * 1.1)})
    if cp["min_risk_atr"] is not None:
        nudges.update({"minrisk -10%": dict(min_risk_atr=cp["min_risk_atr"] * 0.9),
                       "minrisk +10%": dict(min_risk_atr=cp["min_risk_atr"] * 1.1)})
    if cp["vol"] is not None:
        lo, hi = cp["vol"]
        nudges.update({"vol -10%": dict(vol=(lo * 0.9, min(1.0, hi * 0.9) if hi < 1 else 1.0)),
                       "vol +10%": dict(vol=(lo * 1.1, min(1.0, hi * 1.1) if hi < 1 else 1.0))})
    if cp["trend"] is not None:
        nudges.update({"EMA18": dict(trend=18), "EMA22": dict(trend=22)})
    for nm, ov in nudges.items():
        rob["nudges"][nm] = gm(trades(D, dict(cp, **ov)), DAYS_IS)
    res["robustness"] = rob
    print(f"\n== ROBUSTNESS: {a['name']} ==")
    print("in-sample:", json.dumps(rob["in_sample"]))
    print("slip x2:  ", json.dumps(rob["slip2"]))
    print("long:     ", json.dumps(rob["long"]))
    print("short:    ", json.dumps(rob["short"]))
    for y, m in rob["per_year"].items():
        print(f"  {y}: Sh {m['sharpe']} n {m['trades']} PF {m['pf']} $ {m['total_usd']}")
    for nm, m in rob["nudges"].items():
        print(f"  nudge {nm:<14s}: Sh {m['sharpe']} n {m['trades']} PF {m['pf']}")

    # --- 5. validation gate
    if an["test_sharpe_mean"] is not None and an["test_sharpe_mean"] >= 1.0:
        print("\n== VALIDATION (single final candidate) ==")
        raw_all = pd.concat([SM.RAW["in_sample"], SM.RAW["validation"]]).sort_index()
        DV = Data(raw_all, chosen["tf"], *SM.VA)
        vt = trades(DV, cp)
        res["validation"] = {"config": a["name"], "metrics": gm(vt, DAYS_VA),
                             "slip2": gm(trades(DV, dict(cp, slip=2)), DAYS_VA)}
        print(json.dumps(res["validation"]))
    else:
        res["validation"] = None
        res["validation_skipped_reason"] = (f"anchored walk-forward test-year Sharpe mean {an['test_sharpe_mean']} < 1.0; "
                                            "validation not touched per protocol step 5")
        print("\nValidation NOT run:", res["validation_skipped_reason"])

    res["runtime_s"] = round(time.time() - t0)
    (HERE / "refine_sharpe_results.json").write_text(json.dumps(res, indent=1, default=str))
    print(f"\nWrote {HERE / 'refine_sharpe_results.json'} ({res['runtime_s']}s)")


if __name__ == "__main__":
    main()
