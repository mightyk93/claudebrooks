"""VWAP + 21 EMA pullback: Sharpe refinement per docs/mnq_sharpe_guideline.md. Research only; no rule change.

Reuses the original signal / path code of strategies/playbook_shared/11_playbook_backtest.py (imported, not edited):
P11.build, P11.day_signals, P11.ism_days. The day loop of P11.backtest is re-implemented here so that pre-trade
filters can be applied to CANDIDATE signals (so the day rules 1 win / 2 losses / no overlap act on the filtered set),
and the 1m path is re-implemented with a slippage parameter for the doubled-slippage stress test. With all filters
off and slip = 1 tick it reproduces the cross-strategy headline (1,130 trades, -$17,323.5, Sharpe -1.978) exactly;
the script asserts this.

Metrics (guideline): daily net $ per contract-set (3 MNQ, $1.20 RT/micro, 1 tick slip on market entry + stop exit),
zero on no-trade days, over the uniform RTH day universe of strategy_metrics (weekday dates with >=1 RTH bar);
Rf = 0 (P&L in $, no capital base). Sharpe = mean/std*sqrt(252); Sortino = mean/downside-dev*sqrt(252) with
downside-dev = sqrt(mean(min(d,0)^2)) over all days; Calmar = mean*252/|max DD of daily equity|.

Pre-registered grid (<= 60 configs, all logged):
  Stage 1 (36): window {10:00-14:00 base, 10:00-12:00, 10:30-13:00} x news {off, skip FOMC/CPI/NFP days}
                x vol {off, skip prior-day ATR14 pct > 0.67, skip pct < 0.33 (pct over trailing 120 days, past only)}
                x trend {off, trade only with prior-day RTH close vs daily EMA20 of closes}; exit = base 15/30 skip>20.
  Stage 2 (6 per fit window): 6 exit variants on the best stage-1 filter set of the fit window.
  Selection: highest fit-window Sharpe with >= 100 trades in every fit year.
  Fit windows: 2021-22 (-> test 2023 and 2024, no re-tuning); rolling 2022-23 (-> test 2024).
Note: the guideline's "skip 09:30-09:35" lever is structurally N/A here (entries already start 10:00).
Validation is run ONLY if the walk-forward test-year Sharpe average is >= 1.0.

Run: python strategies/playbook_vwap_ema21_pullback/refine_sharpe/refine_sharpe.py
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import os  # noqa: E402
os.chdir(ROOT)
from brooks.data.loader import load_ohlcv  # noqa: E402

OUT = Path(__file__).resolve().parent / "refine_sharpe_results.json"
ET = "America/New_York"
IS = (dt.date(2021, 1, 1), dt.date(2024, 12, 31))
VA = (dt.date(2025, 1, 1), dt.date(2026, 6, 30))


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


P11 = _load("strategies/playbook_shared/11_playbook_backtest.py", "p11_playbook")
P11.ORB_MAX = 65.0
TICK, PV, COMM, QTY = P11.TICK, P11.PV, P11.COMM, P11.QTY

NEWS = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
_d = lambda x: pd.Timestamp(x).tz_convert(ET).date()
FOMC = {_d(x) for x, e in zip(NEWS.ts, NEWS.event) if e.startswith("FOMC")}           # as scripts 11/12
NEWSDAYS = {_d(x) for x, e in zip(NEWS.ts, NEWS.event) if e in ("FOMC", "CPI", "NFP")}  # news-filter lever


# ----------------------------------------------------------------------------- data / day universe
def load_split(split):
    if split == "in_sample":
        return load_ohlcv("data/in_sample/mnq_1m.parquet")
    return pd.concat([load_ohlcv("data/in_sample/mnq_1m.parquet").iloc[-20000:],
                      load_ohlcv("data/validation/mnq_1m.parquet")]).sort_index()   # same warm-up as 11


def universe(raw, lo, hi):
    et = raw.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    td = pd.Series((et[sel] + pd.Timedelta(hours=6)).date).unique()
    return sorted(d for d in td if lo <= d <= hi and d.weekday() < 5)


def daily_features(raw):
    """Per trading date: prior-day ATR14 percentile (trailing 120d, min 60) and prior-day trend sign.
    Uses only RTH bars of days strictly before the date."""
    et = raw.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    r = raw[(m >= 570) & (m < 960)].copy()
    r["td"] = (et[(m >= 570) & (m < 960)] + pd.Timedelta(hours=6)).date
    d = r.groupby("td").agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    pc = d.close.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()

    def pct(s, n=120, mp=60):
        return s.rolling(n, min_periods=mp).apply(lambda w: (w[:-1] < w[-1]).mean() if len(w) > 1 else np.nan, raw=True)

    feats = {}
    for ema_n in (18, 20, 22):
        ema = d.close.ewm(span=ema_n, adjust=False).mean()
        feats[f"trend{ema_n}"] = np.sign(d.close - ema).shift(1)   # known at today's open
    feats["atr_pct"] = pct(atr).shift(1)
    return pd.DataFrame(feats, index=d.index)


def prepare(raw, lo, hi):
    """Cache per-day arrays and the unfiltered candidate signals (setup = vwap)."""
    df, m5, m15 = P11.build(raw)
    ism = P11.ism_days([lo, hi])
    cfg = dict(name="vwap", setup="vwap", S=15, T=30)
    days = []
    for td, g in df.groupby("td"):
        if not (lo <= td <= hi):
            continue
        et = g.et
        mins = et.dt.hour.to_numpy() * 60 + et.dt.minute.to_numpy()
        rth = g[(mins >= 570) & (mins < 960)]
        if len(rth) < 300:
            continue
        rm = mins[(mins >= 570) & (mins < 960)]
        tp = (rth.high + rth.low + rth.close) / 3
        vwap1 = ((tp * rth.volume).cumsum() / rth.volume.cumsum().replace(0, np.nan)).to_numpy()
        d5 = m5.loc[rth.index[0]:rth.index[-1]]
        pos = np.searchsorted(rth.index, d5.index + pd.Timedelta(minutes=4))
        vwap_5 = np.where(pos < len(vwap1), vwap1[np.minimum(pos, len(vwap1) - 1)], np.nan)
        fomc = td in FOMC
        k_flat = int(np.searchsorted(rm, 13 * 60 + 57 if fomc else 15 * 60 + 49, side="right") - 1)
        sigs = sorted(P11.day_signals(rth, d5, m15, vwap_5, fomc, td in ism, cfg), key=lambda x: x[0])
        cands = []
        for ts, side, cdl in sigs:
            k0 = int(np.searchsorted(rth.index, ts))
            cands.append((k0, side, cdl, ts.tz_convert(ET).hour * 60 + ts.tz_convert(ET).minute))  # signal close hm
        days.append(dict(td=td, o=rth.open.to_numpy(), h=rth.high.to_numpy(), l=rth.low.to_numpy(),
                         c=rth.close.to_numpy(), rm=rm, k_flat=k_flat, cands=cands))
    return days


def run_path(o, h, l, c, k0, stop_d, tgt_d, k_flat, slip):
    """= P11.run_path with slippage `slip` ticks on market entry and stop exit (target = limit, no slip)."""
    fill = o[k0] + slip * TICK
    stop, tgt = fill - stop_d, fill + tgt_d
    for k in range(k0, k_flat + 1):
        if l[k] <= stop:
            return min(stop, o[k]) - slip * TICK - fill, k
        if h[k] > tgt:
            return tgt - fill, k
    return c[k_flat] - fill, k_flat


BASE = dict(win=(600, 840), news=False, vol="off", vlo=0.33, vhi=0.67, trend=False, ema=20,
            S=15.0, T=30.0, maxstop=20.0, fixed=False)


def backtest(days, feats, cfg, slip=1):
    rows = []
    for D in days:
        td = D["td"]
        if cfg["news"] and td in NEWSDAYS:
            continue
        ap = feats.atr_pct.get(td, np.nan)
        if cfg["vol"] == "skip_high" and not np.isnan(ap) and ap > cfg["vhi"]:
            continue
        if cfg["vol"] == "skip_low" and not np.isnan(ap) and ap < cfg["vlo"]:
            continue
        tsg = feats[f"trend{cfg['ema']}"].get(td, np.nan) if cfg["trend"] else np.nan
        o, h, l, c, k_flat = D["o"], D["h"], D["l"], D["c"], D["k_flat"]
        busy, wins, losses = -1, 0, 0
        for k0, side, cdl, hm in D["cands"]:
            if wins >= 1 or losses >= 2:
                break
            if not (cfg["win"][0] <= hm <= cfg["win"][1]):
                continue
            if cfg["trend"] and not np.isnan(tsg) and side != tsg:
                continue
            if k0 >= k_flat or k0 <= busy:
                continue
            stop_d = cfg["S"] if cfg["fixed"] else max(cfg["S"], cdl)
            if stop_d > cfg["maxstop"]:
                continue
            O, H, L, C = (o, h, l, c) if side > 0 else (-o, -l, -h, -c)
            pnl, kx = run_path(O, H, L, C, k0, stop_d, cfg["T"], k_flat, slip)
            usd = QTY * (pnl * PV - COMM)
            rows.append(dict(date=td, side=side, usd=usd))
            busy = kx
            wins += usd > 0
            losses += usd <= 0
    return pd.DataFrame(rows, columns=["date", "side", "usd"])


def metrics(t, uni, years=None):
    if years is not None:
        uni = [d for d in uni if d.year in years]
        t = t[t.date.map(lambda d: d.year in years)] if len(t) else t
    usd = t.usd.to_numpy(float)
    daily = t.groupby("date").usd.sum().reindex(uni, fill_value=0.0) if len(t) else pd.Series(0.0, index=uni)
    mu, sd = daily.mean(), daily.std(ddof=1)
    dd = np.sqrt(np.mean(np.minimum(daily.to_numpy(), 0) ** 2))
    eq = np.r_[0.0, daily.cumsum().to_numpy()]
    mdd = float((eq - np.maximum.accumulate(eq)).min())
    gl = -usd[usd < 0].sum()
    nyears = len(uni) / 252.0
    return dict(
        sharpe=round(float(mu / sd * np.sqrt(252)), 3) if sd > 0 else None,
        sortino=round(float(mu / dd * np.sqrt(252)), 3) if dd > 0 else None,
        calmar=round(float(mu * 252 / abs(mdd)), 3) if mdd < 0 else None,
        pf=round(float(usd[usd > 0].sum() / gl), 3) if gl > 0 else None,
        trades=int(len(usd)), trades_per_year=round(len(usd) / nyears, 1),
        win_rate=round(float((usd > 0).mean()), 4) if len(usd) else None,
        avg_usd_trade=round(float(usd.mean()), 2) if len(usd) else None,
        usd_per_day=round(float(mu), 2), total_usd=round(float(usd.sum()), 2), max_dd_usd=round(mdd, 2),
        days=len(uni))


def full(days, feats, uni, cfg, years=None):
    t1, t2 = backtest(days, feats, cfg, 1), backtest(days, feats, cfg, 2)
    return dict(slip1=metrics(t1, uni, years), slip2_stress=metrics(t2, uni, years))


def per_year(t, uni):
    return {str(y): metrics(t, uni, {y}) for y in sorted({d.year for d in uni})}


def name(cfg):
    s = f"win{cfg['win'][0]//60:02d}{cfg['win'][0]%60:02d}-{cfg['win'][1]//60:02d}{cfg['win'][1]%60:02d}"
    s += f"|news={'on' if cfg['news'] else 'off'}|vol={cfg['vol']}|trend={'on' if cfg['trend'] else 'off'}"
    s += f"|S{cfg['S']:g}/T{cfg['T']:g}/max{cfg['maxstop']:g}{'/fixed' if cfg['fixed'] else ''}"
    return s


STAGE1 = [dict(BASE, win=w, news=n, vol=v, trend=tr)
          for w in ((600, 840), (600, 720), (630, 780)) for n in (False, True)
          for v in ("off", "skip_high", "skip_low") for tr in (False, True)]
EXITS = [dict(S=15.0, T=25.0, maxstop=20.0, fixed=False), dict(S=15.0, T=45.0, maxstop=20.0, fixed=False),
         dict(S=20.0, T=40.0, maxstop=25.0, fixed=False), dict(S=20.0, T=60.0, maxstop=25.0, fixed=False),
         dict(S=12.0, T=36.0, maxstop=16.0, fixed=False), dict(S=15.0, T=30.0, maxstop=15.0, fixed=True)]
FIT_A, FIT_B = {2021, 2022}, {2022, 2023}


def main():
    raw = load_split("in_sample")
    uni = universe(raw, *IS)
    feats = daily_features(raw)
    days = prepare(raw, *IS)
    print(f"in-sample: {len(uni)} universe days, {len(days)} script days")

    # --- reproduction + baseline
    tb = backtest(days, feats, BASE)
    rep = metrics(tb, uni)
    print("reproduction:", rep["trades"], rep["total_usd"], rep["sharpe"])
    assert rep["trades"] == 1130 and abs(rep["total_usd"] + 17323.5) < 0.01, "baseline does not reproduce"
    baseline = full(days, feats, uni, BASE)
    baseline["per_year"] = per_year(tb, uni)
    print("BASELINE slip1  :", baseline["slip1"])
    print("BASELINE slip2x :", baseline["slip2_stress"])

    # --- grid
    log, seen = [], {}

    def evaluate(cfg, stage):
        n = name(cfg)
        if n in seen:
            return seen[n]
        t = backtest(days, feats, cfg)
        py = per_year(t, uni)
        e = dict(id=len(log) + 1, stage=stage, name=n, cfg={k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()},
                 all_in_sample=metrics(t, uni), fit_2021_22=metrics(t, uni, FIT_A), fit_2022_23=metrics(t, uni, FIT_B),
                 sharpe_by_year={y: py[y]["sharpe"] for y in py}, trades_by_year={y: py[y]["trades"] for y in py})
        log.append(e)
        seen[n] = e
        print(f"#{e['id']:2d} {stage:8s} {n:70s} IS Sh={e['all_in_sample']['sharpe']:+.2f} "
              f"fit21-22={e['fit_2021_22']['sharpe']:+.2f} fit22-23={e['fit_2022_23']['sharpe']:+.2f} "
              f"yrs={e['sharpe_by_year']} n/yr={e['trades_by_year']}")
        return e

    def eligible(e, fit):
        return all(e["trades_by_year"][str(y)] >= 100 for y in fit)

    def best(entries, fit, key):
        el = [e for e in entries if eligible(e, fit)]
        return max(el, key=lambda e: e[key]["sharpe"]) if el else None

    s1 = [evaluate(c, "stage1") for c in STAGE1]
    picks = {}
    for fit, key, tag in ((FIT_A, "fit_2021_22", "A"), (FIT_B, "fit_2022_23", "B")):
        b1 = best(s1, fit, key)
        s2 = [evaluate(dict(b1["cfg"], win=tuple(b1["cfg"]["win"]), **ex), f"stage2{tag}") for ex in EXITS]
        picks[tag] = best(s1 + s2, fit, key)
    assert len(log) <= 60
    print(f"grid size: {len(log)} configs")

    # --- walk-forward
    cA, cB = picks["A"], picks["B"]
    cfgA = dict(cA["cfg"], win=tuple(cA["cfg"]["win"]))
    tA = backtest(days, feats, cfgA)
    tB = backtest(days, feats, dict(cB["cfg"], win=tuple(cB["cfg"]["win"])))
    wf = dict(
        fixed_fit_2021_22=dict(config=cA["name"], fit=metrics(tA, uni, FIT_A),
                               test_2023=metrics(tA, uni, {2023}), test_2024=metrics(tA, uni, {2024})),
        rolling=dict(fit_2021_22_test_2023=dict(config=cA["name"], test=metrics(tA, uni, {2023})),
                     fit_2022_23_test_2024=dict(config=cB["name"], fit=metrics(tB, uni, FIT_B),
                                                test=metrics(tB, uni, {2024}))))
    tests = [wf["fixed_fit_2021_22"]["test_2023"]["sharpe"], wf["fixed_fit_2021_22"]["test_2024"]["sharpe"],
             wf["rolling"]["fit_2022_23_test_2024"]["test"]["sharpe"]]
    wf["test_sharpe_mean"] = round(float(np.mean(tests)), 3)
    wf["test_sharpes"] = tests
    print("WALK-FORWARD:", json.dumps(wf, indent=1))

    # --- robustness on the chosen candidate (cfgA)
    rob = dict(config=cA["name"], all_in_sample=full(days, feats, uni, cfgA), per_year=per_year(tA, uni))
    nud = {}
    params = ["S", "T"]
    if not cfgA["fixed"]:
        params.append("maxstop")          # fixed stop: stop distance = S, maxstop moves with S
    if cfgA["vol"] == "skip_low":
        params.append("vlo")
    if cfgA["vol"] == "skip_high":
        params.append("vhi")
    if cfgA["trend"]:
        params.append("ema")
    for p in params:
        for f in (0.9, 1.1):
            c = dict(cfgA)
            c[p] = int(round(c[p] * f)) if p == "ema" else c[p] * f
            if p == "S" and cfgA["fixed"]:
                c["maxstop"] = c["S"]
            if p == "ema" and c[p] not in (18, 22):
                c[p] = 18 if f < 1 else 22
            m = metrics(backtest(days, feats, c), uni)
            nud[f"{p}x{f}"] = dict(sharpe=m["sharpe"], trades=m["trades"], pf=m["pf"])
    rob["nudges_pm10pct"] = nud
    sides = {}
    for s, lab in ((1, "long"), (-1, "short")):
        sides[lab] = metrics(tA[tA.side == s], uni)
    rob["long_short"] = sides
    print("ROBUSTNESS:", json.dumps(rob, indent=1))

    # --- validation gate
    validation = None
    gate = wf["test_sharpe_mean"] >= 1.0
    if gate:
        rv = load_split("validation")
        uv = universe(rv, *VA)
        dv = prepare(rv, *VA)
        fv = daily_features(rv)
        validation = full(dv, fv, uv, cfgA)
        print("VALIDATION:", validation)
    else:
        print(f"VALIDATION NOT RUN: walk-forward test Sharpe mean {wf['test_sharpe_mean']} < 1.0")

    res = dict(
        strategy="vwap_ema21", generated=str(dt.date.today()), holdout="never read",
        metric_notes="Daily net $ (3 MNQ) over uniform RTH day universe incl. zero days; Rf=0; Sharpe/Sortino x sqrt(252); "
                     "Calmar = mean*252/|maxDD daily equity|; slip2_stress = 2 ticks on entry and stop exits.",
        baseline=baseline, grid_size=len(log), grid_log=log,
        chosen=dict(config=cA["name"], cfg=cA["cfg"], selected_on="2021-22 Sharpe, >=100 trades each fit year"),
        rolling_choice_2022_23=dict(config=cB["name"], cfg=cB["cfg"]),
        walk_forward=wf, robustness=rob, validation_gate_passed=bool(gate), validation=validation)
    OUT.write_text(json.dumps(res, indent=1, default=str))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
