"""S3 failed breakout (Brooks) - Sharpe refinement per docs/mnq_sharpe_guideline.md. Research only.

Pipeline is the same as strategies/_cross_strategy/metrics/strategy_metrics.py run_brooks():
detect -> apply_filters -> simulate, $ = qty * (pnl_pts * $2 - $1.20), qty = max(1, sizing.contracts($125, stop)).
All parameter changes are made on a deep copy of params in this script (params.yaml / src untouched).
Extra filters (news day, trend, volatility regime) are applied here to the filtered setups, using only data
from days strictly before the signal day. data/holdout/ is never read.

Metrics: annualised Sharpe from DAILY net $ P&L over the uniform RTH day universe (zero on no-trade days),
Rf = 0, mean/std*sqrt(252). Sortino uses the downside deviation sqrt(mean(min(daily,0)^2)). Calmar =
mean daily $ * 252 / |max DD of daily equity|.

Run:  python strategies/brooks_s3_failed_breakout/refine_sharpe/refine_sharpe.py
"""
from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))

from brooks.config import load_params  # noqa: E402
from brooks.data.loader import load_ohlcv, resample, tag_sessions  # noqa: E402
from brooks.data.calendars import load_news, load_early_closes  # noqa: E402
from brooks.detectors import failed_breakout  # noqa: E402
from brooks.features.core import build_features  # noqa: E402
from brooks.backtest.filters import apply_filters  # noqa: E402
from brooks.backtest.simulator import simulate  # noqa: E402
from brooks.risk.sizing import contracts  # noqa: E402

ET = "America/New_York"
P = load_params()
NEWS, EARLY = load_news(), load_early_closes()
RISK_USD = float(P["sizing"]["default_risk"])
NEWS_DAYS = {t.tz_convert(ET).date() for t, e in zip(NEWS.ts, NEWS.event) if e in ("FOMC", "CPI", "NFP")}
IS = (dt.date(2021, 1, 1), dt.date(2024, 12, 31))
VA = (dt.date(2025, 1, 1), dt.date(2026, 6, 30))
MIN_TPY = 100


# ----------------------------------------------------------------------------- data
def rth_days(raw, lo, hi):
    et = raw.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    td = pd.Series((et[sel] + pd.Timedelta(hours=6)).date).unique()
    return sorted(d for d in td if lo <= d <= hi and d.weekday() < 5)


def daily_features(raw, ema_len=20, pct_win=252, min_per=60):
    """Per trading date d: trend = sign(close[d-1] - EMA(close)[d-1]); atr_pct = percentile of ATR14[d-1]
    within the trailing pct_win daily ATR values ending d-1. Only past days are used."""
    et = raw.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    r = raw[(m >= 570) & (m < 960)]
    d = pd.Series(r.index.tz_convert(ET).date, index=r.index)
    g = r.groupby(d.values).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    pc = g.close.shift(1)
    tr = pd.concat([g.high - g.low, (g.high - pc).abs(), (g.low - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14, min_periods=14).mean()
    pct = atr.rolling(pct_win, min_periods=min_per).apply(lambda w: (w <= w[-1]).mean(), raw=True)
    ema = g.close.ewm(span=ema_len, adjust=False).mean()
    trend = np.sign(g.close - ema)
    return pd.DataFrame({"trend": trend.shift(1), "atr_pct": pct.shift(1)})


def prepare(split):
    raw = load_ohlcv(f"data/{split}/mnq_1m.parquet")
    m5 = tag_sessions(resample(raw, "5min"))
    f = build_features(m5, P)
    setups = failed_breakout.detect(m5, P)
    lo, hi = IS if split == "in_sample" else VA
    days = rth_days(raw, lo, hi)
    draw = raw if split == "in_sample" else pd.concat([load_ohlcv("data/in_sample/mnq_1m.parquet"), raw]).sort_index()
    dfeat = {L: daily_features(draw, ema_len=L) for L in (18, 20, 22)}
    return dict(m5=m5, f=f, setups=setups, days=days, dfeat=dfeat)


# ----------------------------------------------------------------------------- run one config
BASE = dict(target_r=3.0, start="09:30", end="11:30", news_day=False, trend="off", vol="off",
            vol_lo=1 / 3, vol_hi=2 / 3, ema_len=20, stop_mult=1.0)


def run(D, cfg, slip=None):
    c = dict(BASE, **cfg)
    q = copy.deepcopy(P)
    q["orders"]["target_r"] = c["target_r"]
    q["filters"]["window_start_et"] = c["start"]
    q["filters"]["window_end_et"] = c["end"]
    st = D["setups"]
    if c["stop_mult"] != 1.0:
        st = [dataclasses.replace(s, stop=s.entry - s.direction * c["stop_mult"] * s.risk_pts) for s in st]
    st, _ = apply_filters(st, D["f"], q, NEWS)
    df = D["dfeat"][c["ema_len"]]
    tdate = D["m5"]["trading_date"].to_numpy()
    keep = []
    for s in st:
        day = tdate[s.signal_idx]
        if c["news_day"] and day in NEWS_DAYS:
            continue
        row = df.loc[day] if day in df.index else None
        if c["trend"] != "off" and row is not None and not np.isnan(row.trend) and row.trend != 0:
            agree = row.trend == s.direction
            if (c["trend"] == "with" and not agree) or (c["trend"] == "counter" and agree):
                continue
        if c["vol"] != "off" and row is not None and not np.isnan(row.atr_pct):
            if c["vol"] == "skip_low" and row.atr_pct < c["vol_lo"]:
                continue
            if c["vol"] == "skip_high" and row.atr_pct > c["vol_hi"]:
                continue
        keep.append(s)
    tr = simulate(keep, D["f"], q, news=NEWS, early_close=EARLY, slip_ticks=slip)
    pv, comm = q["instrument"]["point_value"], q["costs"]["commission_rt"]
    rows = [dict(date=x.trading_date, dir=x.direction, r_net=x.r_net,
                 usd=max(1, contracts(q, RISK_USD, x.risk_pts)) * (x.pnl_pts * pv - comm)) for x in tr]
    return pd.DataFrame(rows, columns=["date", "dir", "r_net", "usd"])


# ----------------------------------------------------------------------------- metrics
def metrics(t, days, years=None):
    if years is not None:
        days = [d for d in days if d.year in years]
        t = t[[d.year in years for d in t.date]] if len(t) else t
    usd = t.usd.to_numpy(float)
    n = len(usd)
    daily = t.groupby("date").usd.sum().reindex(sorted(set(days) | set(t.date)), fill_value=0.0)
    x = daily.to_numpy(float)
    sd = x.std(ddof=1)
    dd_sd = np.sqrt(np.mean(np.minimum(x, 0) ** 2))
    eq = np.r_[0.0, np.cumsum(x)]
    mdd = float((eq - np.maximum.accumulate(eq)).min())
    gl = -usd[usd < 0].sum()
    nyears = len(days) / 252.0
    r = lambda v, k=3: None if v is None or not np.isfinite(v) else round(float(v), k)
    return dict(
        trades=n, trades_per_year=r(n / nyears, 1), days=len(days),
        sharpe=r(x.mean() / sd * np.sqrt(252)) if sd > 0 else None,
        sortino=r(x.mean() / dd_sd * np.sqrt(252)) if dd_sd > 0 else None,
        calmar=r(x.mean() * 252 / abs(mdd)) if mdd < 0 else None,
        pf=r(usd[usd > 0].sum() / gl) if gl > 0 else None,
        win_rate=r((usd > 0).mean()) if n else None,
        avg_usd=r(usd.mean(), 2) if n else None, total_usd=r(usd.sum(), 1), max_dd_usd=r(mdd, 1),
        avg_r=r(t.r_net.mean(), 4) if n else None)


def full(D, cfg, years=None):
    return dict(base=metrics(run(D, cfg), D["days"], years), stress_2tick=metrics(run(D, cfg, slip=2), D["days"], years))


# ----------------------------------------------------------------------------- pre-registered grid (60)
TARGETS = (1.0, 1.5, 2.0, 3.0)


def grid():
    g = []
    for tr in TARGETS:                                   # block A: time-of-day open skip x news-day filter
        for start in ("09:30", "09:35"):
            for nd in (False, True):
                g.append(dict(block="A", target_r=tr, start=start, news_day=nd))
    for tr in TARGETS:                                   # block B: trend x vol regime (open skip + news on)
        for trend in ("off", "with", "counter"):
            for vol in ("off", "skip_low", "skip_high"):
                if trend == "off" and vol == "off":
                    continue
                g.append(dict(block="B", target_r=tr, start="09:35", news_day=True, trend=trend, vol=vol))
    for tr in TARGETS:                                   # block C: entry window end (open skip + news on)
        for end in ("11:00", "13:00", "15:00"):
            g.append(dict(block="C", target_r=tr, start="09:35", news_day=True, end=end))
    assert len(g) <= 60
    return g


def cfg_only(c):
    return {k: v for k, v in c.items() if k != "block"}


def name(c):
    c = dict(BASE, **c)
    return (f"{c['target_r']}R {c['start']}-{c['end']} news={'Y' if c['news_day'] else 'N'} trend={c['trend']} "
            f"vol={c['vol']}" + (f" stop×{c['stop_mult']}" if c['stop_mult'] != 1 else ""))


def pick(log, fit_key):
    ok = [g for g in log if g[fit_key]["trades_per_year"] >= MIN_TPY and g[fit_key]["sharpe"] is not None]
    return max(ok, key=lambda g: g[fit_key]["sharpe"]) if ok else None


def main():
    print("preparing in-sample (detector over 2021-2024 5m bars) ...", flush=True)
    D = prepare("in_sample")
    out = dict(generated=dt.date.today().isoformat(), holdout="untouched",
               notes="Sharpe from daily net $ P&L incl. zero days, Rf = 0, sqrt(252). $ via $125-risk sizing (min 1 MNQ). "
                     "Costs $1.20 RT + 1 tick per side; stress = 2 ticks per side.")
    # 1. baseline
    base = {"in_sample": full(D, {}), "per_year": {y: metrics(run(D, {}), D["days"], {y}) for y in range(2021, 2025)}}
    out["baseline"] = dict(config=name({}), **base)
    print("\nBASELINE", name({}))
    print("  base  ", base["in_sample"]["base"])
    print("  stress", base["in_sample"]["stress_2tick"])
    for y, m in base["per_year"].items():
        print(f"  {y} sharpe={m['sharpe']} trades={m['trades']}")

    # 2. grid
    log = []
    print(f"\nGRID ({len(grid())} configs): fit21-22 | 2023 | 2024 | fit22-23 | IS all")
    for c in grid():
        t = run(D, cfg_only(c))
        rec = dict(id=len(log), block=c["block"], config=cfg_only(c), name=name(cfg_only(c)),
                   in_sample=metrics(t, D["days"]), fit_2021_22=metrics(t, D["days"], {2021, 2022}),
                   y2023=metrics(t, D["days"], {2023}), y2024=metrics(t, D["days"], {2024}),
                   fit_2022_23=metrics(t, D["days"], {2022, 2023}))
        log.append(rec)
        print(f"  #{rec['id']:2d} {c['block']} {rec['name']:62s} "
              f"{rec['fit_2021_22']['sharpe']!s:>7} ({rec['fit_2021_22']['trades_per_year']:>5}/y) | "
              f"{rec['y2023']['sharpe']!s:>7} | {rec['y2024']['sharpe']!s:>7} | {rec['fit_2022_23']['sharpe']!s:>7} | "
              f"IS {rec['in_sample']['sharpe']!s:>7} PF {rec['in_sample']['pf']} n/y {rec['in_sample']['trades_per_year']}",
              flush=True)
    out["grid_size"] = len(log)
    out["grid_log"] = log

    # 3. walk-forward selection
    a = pick(log, "fit_2021_22")
    r2 = pick(log, "fit_2022_23")
    wf = dict(
        anchored=dict(chosen_id=a["id"], chosen=a["name"], fit_2021_22=a["fit_2021_22"], test_2023=a["y2023"],
                      test_2024=a["y2024"],
                      test_mean_sharpe=round((a["y2023"]["sharpe"] + a["y2024"]["sharpe"]) / 2, 3)) if a else None,
        rolling=dict(fold1=dict(fit="2021-22", chosen_id=a["id"], chosen=a["name"], test_2023=a["y2023"]["sharpe"]) if a else None,
                     fold2=dict(fit="2022-23", chosen_id=r2["id"], chosen=r2["name"], test_2024=r2["y2024"]["sharpe"]) if r2 else None))
    if a and r2:
        wf["rolling"]["test_mean_sharpe"] = round((a["y2023"]["sharpe"] + r2["y2024"]["sharpe"]) / 2, 3)
    out["walk_forward"] = wf
    print("\nWALK-FORWARD")
    print(json.dumps(wf, indent=1, default=str))
    out["chosen_config"] = dict(id=a["id"], name=a["name"], config=a["config"]) if a else None
    if not a:
        print("no config keeps >= 100 trades/yr")
        OUTF.write_text(json.dumps(out, indent=1, default=str)); return

    # 4. robustness on the chosen candidate
    c0 = a["config"]
    rob = {"chosen_full_in_sample": full(D, c0)}
    nud = {"target_r x0.9": dict(c0, target_r=dict(BASE, **c0)["target_r"] * 0.9),
           "target_r x1.1": dict(c0, target_r=dict(BASE, **c0)["target_r"] * 1.1),
           "stop x0.9": dict(c0, stop_mult=0.9), "stop x1.1": dict(c0, stop_mult=1.1)}
    cc = dict(BASE, **c0)
    if cc["vol"] != "off":
        k = "vol_lo" if cc["vol"] == "skip_low" else "vol_hi"
        nud[f"{k} x0.9"] = dict(c0, **{k: cc[k] * 0.9}); nud[f"{k} x1.1"] = dict(c0, **{k: cc[k] * 1.1})
    if cc["trend"] != "off":
        nud["ema_len 18"] = dict(c0, ema_len=18); nud["ema_len 22"] = dict(c0, ema_len=22)
    rob["nudges"] = {k: metrics(run(D, v), D["days"]) for k, v in nud.items()}
    t = run(D, c0)
    rob["per_year"] = {y: metrics(t, D["days"], {y}) for y in range(2021, 2025)}
    rob["long"] = metrics(t[t.dir == 1], D["days"]); rob["short"] = metrics(t[t.dir == -1], D["days"])
    out["robustness"] = rob
    print("\nROBUSTNESS", a["name"])
    print("  base  ", rob["chosen_full_in_sample"]["base"])
    print("  stress", rob["chosen_full_in_sample"]["stress_2tick"])
    for k, m in rob["nudges"].items():
        print(f"  {k:14s} sharpe={m['sharpe']} pf={m['pf']} n/y={m['trades_per_year']}")
    for y, m in rob["per_year"].items():
        print(f"  {y} sharpe={m['sharpe']} pf={m['pf']} trades={m['trades']}")
    print(f"  long  sharpe={rob['long']['sharpe']} n={rob['long']['trades']}  short sharpe={rob['short']['sharpe']} n={rob['short']['trades']}")

    # 5. validation gate
    gate = wf["anchored"]["test_mean_sharpe"]
    if gate >= 1.0:
        print("\nVALIDATION (gate passed) ...", flush=True)
        V = prepare("validation")
        out["validation"] = full(V, c0)
        print(out["validation"])
    else:
        out["validation"] = None
        out["validation_skipped_reason"] = f"anchored walk-forward test-year mean Sharpe {gate} < 1.0; validation not touched"
        print("\nVALIDATION not run:", out["validation_skipped_reason"])
    OUTF.write_text(json.dumps(out, indent=1, default=str))
    print(f"wrote {OUTF}")


OUTF = HERE / "refine_sharpe_results.json"
if __name__ == "__main__":
    main()
