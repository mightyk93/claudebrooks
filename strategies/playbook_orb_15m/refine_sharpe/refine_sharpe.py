"""Sharpe refinement study for the 15m ORB (docs/mnq_sharpe_guideline.md). Research only; changes no rule.

Usage (from anywhere):  python strategies/playbook_orb_15m/refine_sharpe/refine_sharpe.py orb_atr|orb_fixed

Two separate studies, each with its own pre-registered grid (48 configs each, <= 60):
  orb_atr   : 13_orb_atr CANDIDATE at the v0.8 paper risk $175 (range <= .27 ATR, stop .08, tgt .16, BE = stop,
              15-min kill, size min(3, floor($175 / stop$)), 1 win / 2 losses / -$240 per day).
  orb_fixed : 12_playbook_v2 'ORB 3 MNQ + BE + kill (no probe)': range <= 65 pts, stop 20, tgt 40, BE at +T/2,
              3 MNQ, v2 day rule (1 win, lock at 3 losses or -$120).
Trade logic is the original code: signals from 11_playbook_backtest.day_signals, in-trade management from
12_playbook_v2_management.manage. Only filters around them are added. Data: data/in_sample (2021-2024); validation
only for the single final candidate and only if the walk-forward gate passes. data/holdout/ is never read.

Metrics (guideline section 3/5): daily net $ P&L over the uniform RTH day universe (1,031 in-sample days, zero on
no-trade days, same universe as strategies/_cross_strategy/metrics), Rf = 0, P&L in $ (not % returns).
  Sharpe  = mean(daily) / std(daily, ddof=1) * sqrt(252)
  Sortino = mean(daily) / sqrt(mean(min(daily, 0)^2)) * sqrt(252)
  Calmar  = mean(daily) * 252 / |max drawdown of the daily equity curve|
Stress = slippage doubled (12.manage's TICK 0.25 -> 0.50: entry, stop and kill fills; the +1 tick BE offset also
becomes +2 ticks).

Pre-registered levers (guideline-motivated). The 09:30-09:35 skip is already built in: the range is 09:30-09:45
and the first possible entry is after the 09:50 close.
  wend   : last 5m signal close 11:00 (base) | 10:30 (narrower entry window)
  news   : off | no entries on FOMC, CPI or NFP days (config/news_calendar.csv, ET date)
  vol    : none | skip day if prior-day ATR(14) percentile > 80 | skip if < 20; percentile vs the trailing
           250 sessions' ATR values (needs >= 60, else no filter). Past data only.
  trend  : off | take only breakouts in the direction of (prior RTH close vs EMA20 of RTH closes up to the prior day)
  stop/target : orb_atr (.08/.16) | (.10/.20) ATR;  orb_fixed (20/40) | (25/50) pts. BE = stop distance (= T/2).
Selection (fixed before the run): highest 2021-22 Sharpe among configs with >= 100 trades in 2021 AND in 2022;
then 2023 and 2024 reported separately, no re-tuning. Rolling: fit 2021-22 -> test 2023; fit 2022-23 -> test 2024
(same rule, >= 100 trades in each fit year). Validation gate: mean(2023, 2024 Sharpe of the 2021-22 pick) >= 1.0.
"""
from __future__ import annotations

import datetime as dt
import itertools
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "strategies" / "playbook_shared"))
P = __import__("11_playbook_backtest")
M = __import__("12_playbook_v2_management")
B = __import__("13_orb_atr")
from brooks.data.loader import load_ohlcv  # noqa: E402

ET, PV = "America/New_York", 2.0
IS = (dt.date(2021, 1, 1), dt.date(2024, 12, 31))
VA = (dt.date(2025, 1, 1), dt.date(2026, 6, 30))
OUTDIR = Path(__file__).resolve().parent
SPANS = (18, 20, 22)                       # EMA spans precomputed (20 = registered; 18/22 = +-10% nudges)


# ----------------------------------------------------------------------------- day universe and metrics
def uniform_days(raw, lo, hi):
    """Same universe as strategies/_cross_strategy/metrics: weekday trading dates with >= 1 RTH bar."""
    et = raw.index.tz_convert(ET); m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    td = pd.Series((et[sel] + pd.Timedelta(hours=6)).date).unique()
    return sorted(d for d in td if lo <= d <= hi and d.weekday() < 5)


def metrics(t: pd.DataFrame, days: list) -> dict:
    days = list(days); dset = set(days)
    t = t[t.td.isin(dset)] if len(t) else t
    usd = t.usd.to_numpy(float) if len(t) else np.array([])
    daily = (t.groupby("td").usd.sum() if len(t) else pd.Series(dtype=float)).reindex(days, fill_value=0.0)
    d = daily.to_numpy(float)
    sd = d.std(ddof=1) if len(d) > 1 else 0.0
    dn = np.sqrt(np.mean(np.minimum(d, 0) ** 2)) if len(d) else 0.0
    eq = np.r_[0.0, np.cumsum(d)]; mdd = float((eq - np.maximum.accumulate(eq)).min())
    gl = -usd[usd < 0].sum(); years = len(days) / 252.0
    r = lambda x, n=3: None if x is None or not np.isfinite(x) else round(float(x), n)
    return dict(
        trades=int(len(usd)), days=len(days), trades_per_year=r(len(usd) / years, 1) if years else None,
        sharpe=r(d.mean() / sd * np.sqrt(252)) if sd > 0 else None,
        sortino=r(d.mean() / dn * np.sqrt(252)) if dn > 0 else None,
        calmar=r(d.mean() * 252 / abs(mdd)) if mdd < 0 else None,
        pf=r(usd[usd > 0].sum() / gl) if gl > 0 else None,
        win_rate=r((usd > 0).mean(), 4) if len(usd) else None,
        avg_usd_per_trade=r(usd.mean(), 2) if len(usd) else None,
        usd_per_day=r(d.mean(), 2), total_usd=r(usd.sum(), 2), max_dd_usd=r(mdd, 2))


def year_days(days, years):
    return [d for d in days if d.year in years]


# ----------------------------------------------------------------------------- per-day precompute
def news_dates():
    n = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
    ev = {e: {pd.Timestamp(x).tz_convert(ET).date() for x, ee in zip(n.ts, n.event) if ee == e}
          for e in ("FOMC", "FOMC_MINUTES", "CPI", "NFP")}
    fomc_flat = ev["FOMC"] | ev["FOMC_MINUTES"]          # original scripts' FOMC-day early flat (13:58)
    blackout = ev["FOMC"] | ev["CPI"] | ev["NFP"]         # news filter lever
    return fomc_flat, blackout


def daily_features(raw):
    """Causal per-date features: ATR(14) known before the open (13's daily_atr), its trailing percentile, and
    the prior-day trend sign vs an EMA of RTH closes (EMA through the prior day)."""
    atr = B.daily_atr(raw)
    vals = atr.to_numpy()
    pct = np.full(len(vals), np.nan)
    for i in range(len(vals)):
        if np.isnan(vals[i]): continue
        w = vals[max(0, i - 250):i]; w = w[~np.isnan(w)]
        if len(w) >= 60: pct[i] = (w <= vals[i]).mean()
    et = raw.index.tz_convert(ET); m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    close = raw[sel].groupby(et[sel].date).close.last()
    trend = {}
    for sp in SPANS:
        ema = close.ewm(span=sp, adjust=False).mean()
        trend[sp] = np.sign(close - ema).shift(1)          # known before today's open
    return atr, pd.Series(pct, index=atr.index), trend


def prep(raw, lo, hi):
    fomc_flat, blackout = news_dates()
    df, m5, m15 = P.build(raw)
    ism = P.ism_days([lo, hi])
    atr, pct, trend = daily_features(raw)
    P.ORB_MAX = 1e9                                        # range filter applied below, per config
    out = []
    for td, g in df.groupby("td"):
        if not (lo <= td <= hi): continue
        mins = g.et.dt.hour.to_numpy() * 60 + g.et.dt.minute.to_numpy()
        sel = (mins >= 570) & (mins < 960); rth = g[sel]
        if len(rth) < 300: continue
        rm = mins[sel]
        d5 = m5.loc[rth.index[0]:rth.index[-1]]
        fomc = td in fomc_flat
        o, h, l, c = (rth[k].to_numpy() for k in ("open", "high", "low", "close"))
        k_flat = int(np.searchsorted(rm, 13 * 60 + 57 if fomc else 15 * 60 + 49, side="right") - 1)
        orb = (rm >= 570) & (rm < 585)
        rng = float(h[orb].max() - l[orb].min()) if orb.any() else np.nan
        sigs = []
        for ts, side, _ in sorted(P.day_signals(rth, d5, m15, None, fomc, td in ism, {"setup": "orbA"}),
                                  key=lambda x: x[0]):
            tl = ts.tz_convert(ET); sigs.append((int(np.searchsorted(rth.index, ts)), side, tl.hour * 60 + tl.minute))
        out.append(dict(td=td, o=o, h=h, l=l, c=c, end5=(rm + 1) % 5 == 0, k_flat=k_flat, rng=rng, sigs=sigs,
                        atr=atr.get(td, np.nan), pct=pct.get(td, np.nan),
                        trend={sp: trend[sp].get(td, np.nan) for sp in SPANS}, news=td in blackout))
    P.ORB_MAX = 65.0
    return out


# ----------------------------------------------------------------------------- simulation
def simulate(days, cfg, strat):
    rows = []
    for d in days:
        if cfg["news"] and d["news"]: continue
        if cfg["vol"] and not np.isnan(d["pct"]):
            kind, thr = cfg["vol"]
            if (kind == "hi" and d["pct"] > thr) or (kind == "lo" and d["pct"] < thr): continue
        if strat == "orb_atr":
            a = d["atr"]
            if np.isnan(a): continue                      # as in 13: no ATR, no day
            rng_max, S, T = cfg["range"] * a, cfg["stop"] * a, cfg["tgt"] * a
            qty = int(min(3, np.floor(cfg["risk"] / (S * PV))))
            if qty < 1: continue
            max_losses, lock = 2, -240.0
        else:
            rng_max, S, T, qty, max_losses, lock = cfg["range"], cfg["stop"], cfg["tgt"], 3, 3, -120.0
        if not (d["rng"] <= rng_max): continue
        tr = d["trend"][cfg["span"]] if cfg["trend"] else None
        o, h, l, c = d["o"], d["h"], d["l"], d["c"]
        busy, wins, losses, day_usd = -1, 0, 0, 0.0
        for k0, side, hm in d["sigs"]:
            if wins >= 1 or losses >= max_losses or day_usd <= lock: break
            if hm > cfg["wend"]: continue
            if cfg["trend"] and not (tr == side): continue
            if k0 >= d["k_flat"] or k0 <= busy: continue
            O, H, L, C = (o, h, l, c) if side > 0 else (-o, -l, -h, -c)
            usd, worst, kx = M.manage(O, H, L, C, d["end5"], k0, d["k_flat"], S, T, mode="v2", probe=False,
                                      qty3=qty, be_at=S)
            rows.append(dict(td=d["td"], usd=usd, side=side, qty=qty))
            busy = kx; day_usd += usd; wins += usd > 0; losses += usd <= 0
    return pd.DataFrame(rows, columns=["td", "usd", "side", "qty"])


def stressed(days, cfg, strat):
    M.TICK = 0.5
    try:
        return simulate(days, cfg, strat)
    finally:
        M.TICK = 0.25


BASE = {"orb_atr": dict(range=0.27, stop=0.08, tgt=0.16, risk=175.0, wend=660, news=False, vol=None, trend=False, span=20),
        "orb_fixed": dict(range=65.0, stop=20.0, tgt=40.0, wend=660, news=False, vol=None, trend=False, span=20)}
ST = {"orb_atr": [(0.08, 0.16), (0.10, 0.20)], "orb_fixed": [(20.0, 40.0), (25.0, 50.0)]}


def grid(strat):
    g = []
    for wend, news, vol, trend, (s, t) in itertools.product((660, 630), (False, True), (None, ("hi", 0.80), ("lo", 0.20)),
                                                            (False, True), ST[strat]):
        g.append(dict(BASE[strat], wend=wend, news=news, vol=vol, trend=trend, stop=s, tgt=t))
    assert len(g) <= 60
    return g


def label(c):
    v = "none" if not c["vol"] else f"{c['vol'][0]}{c['vol'][1]:.2f}"
    return (f"wend={c['wend'] // 60}:{c['wend'] % 60:02d} news={'on' if c['news'] else 'off'} vol={v} "
            f"trend={'ema' + str(c['span']) if c['trend'] else 'off'} stop={c['stop']:g} tgt={c['tgt']:g} range={c['range']:g}")


def jcfg(c):
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in c.items()}


def per_year(t, days):
    return {y: metrics(t, year_days(days, {y})) for y in sorted({d.year for d in days})}


def pick(log, fit_years):
    ok = [r for r in log if all(r["per_year"][y]["trades"] >= 100 for y in fit_years)]
    key = "fit_" + "_".join(str(y) for y in fit_years)
    ok = [r for r in ok if r[key]["sharpe"] is not None]
    return (max(ok, key=lambda r: r[key]["sharpe"]) if ok else None), len(ok)


def fmt(m):
    s = lambda k: "n/a" if m[k] is None else m[k]
    return (f"tr={m['trades']} tr/yr={m['trades_per_year']} Sh={s('sharpe')} So={s('sortino')} Cal={s('calmar')} "
            f"PF={s('pf')} win={s('win_rate')} $/tr={s('avg_usd_per_trade')} $/day={m['usd_per_day']} DD={m['max_dd_usd']}")


def main(strat):
    raw = load_ohlcv("data/in_sample/mnq_1m.parquet")
    U = uniform_days(raw, *IS)
    print(f"[{strat}] in-sample uniform days = {len(U)}; Rf = 0; daily P&L in $")
    D = prep(raw, *IS)
    res = {"strategy": strat, "metric_notes": __doc__.split("Metrics")[1].split("Pre-registered")[0].strip(),
           "day_universe_in_sample": len(U)}

    # 1. baseline
    base = BASE[strat]; tb = simulate(D, base, strat); tbs = stressed(D, base, strat)
    res["baseline"] = dict(config=jcfg(base), in_sample=metrics(tb, U), stress_2tick=metrics(tbs, U),
                           per_year=per_year(tb, U))
    print("BASELINE      ", fmt(res["baseline"]["in_sample"]))
    print("BASELINE 2tick", fmt(res["baseline"]["stress_2tick"]))
    for y, m in res["baseline"]["per_year"].items(): print(f"  {y}: {fmt(m)}")

    # 2. grid
    log = []
    for i, c in enumerate(grid(strat)):
        t = simulate(D, c, strat)
        r = dict(id=i, label=label(c), config=jcfg(c), in_sample=metrics(t, U), per_year=per_year(t, U),
                 fit_2021_2022=metrics(t, year_days(U, {2021, 2022})), fit_2022_2023=metrics(t, year_days(U, {2022, 2023})))
        log.append(r)
        py = " ".join(f"{y}:{m['trades']}/{m['sharpe']}" for y, m in r["per_year"].items())
        print(f"G{i:02d} {r['label']} | IS Sh={r['in_sample']['sharpe']} tr={r['in_sample']['trades']} "
              f"| 21-22 Sh={r['fit_2021_2022']['sharpe']} | yr trades/Sh {py}")
    res["grid_size"] = len(log)
    res["grid_log"] = log

    # 3. walk-forward selection
    sel, n_ok = pick(log, (2021, 2022))
    sel2, n_ok2 = pick(log, (2022, 2023))
    res["selection_rule"] = "max 2021-22 Sharpe among configs with >= 100 trades in each fit year"
    res["eligible_configs_fit_2021_2022"] = n_ok
    res["eligible_configs_fit_2022_2023"] = n_ok2
    print(f"eligible (>=100 trades in 2021 and 2022): {n_ok}/{len(log)}; (2022 and 2023): {n_ok2}/{len(log)}")
    if sel is None:
        # report the best-by-fit-Sharpe regardless of the trade floor, flagged, so the reader sees what was lost
        alt = max((r for r in log if r["fit_2021_2022"]["sharpe"] is not None), key=lambda r: r["fit_2021_2022"]["sharpe"])
        res["chosen"] = None
        res["best_ignoring_trade_floor"] = dict(id=alt["id"], label=alt["label"], fit_2021_2022=alt["fit_2021_2022"],
                                                test_2023=alt["per_year"][2023], test_2024=alt["per_year"][2024])
        print("NO config meets the >= 100 trades/yr floor in 2021 and 2022.")
        print("best ignoring floor:", alt["label"], "| 21-22", fmt(alt["fit_2021_2022"]))
        print("   2023", fmt(alt["per_year"][2023])); print("   2024", fmt(alt["per_year"][2024]))
        chosen = alt; flagged = True
    else:
        res["chosen"] = dict(id=sel["id"], label=sel["label"], config=sel["config"])
        chosen = sel; flagged = False
    c = {k: (tuple(v) if isinstance(v, list) else v) for k, v in chosen["config"].items()}
    t23, t24 = chosen["per_year"][2023]["sharpe"], chosen["per_year"][2024]["sharpe"]
    wf_mean = None if t23 is None or t24 is None else round((t23 + t24) / 2, 3)
    roll24 = sel2["per_year"][2024] if sel2 else None
    res["walk_forward"] = dict(
        chosen_flagged_below_trade_floor=flagged,
        anchored_fit_2021_2022=chosen["fit_2021_2022"], test_2023=chosen["per_year"][2023],
        test_2024=chosen["per_year"][2024], test_mean_sharpe=wf_mean,
        rolling=dict(fit_2021_2022_test_2023=dict(pick=chosen["label"], test=chosen["per_year"][2023]),
                     fit_2022_2023_test_2024=dict(pick=sel2["label"] if sel2 else None,
                                                  fit=sel2["fit_2022_2023"] if sel2 else None, test=roll24)))
    print(f"CHOSEN{' (FLAGGED: below trade floor)' if flagged else ''}: {chosen['label']}")
    print("  fit 21-22:", fmt(chosen["fit_2021_2022"]))
    print("  test 2023:", fmt(chosen["per_year"][2023]))
    print("  test 2024:", fmt(chosen["per_year"][2024]))
    print(f"  anchored test mean Sharpe = {wf_mean}")
    if sel2:
        print(f"  rolling fit 22-23 pick: {sel2['label']} -> test 2024: {fmt(roll24)}")
    else:
        print("  rolling fit 22-23: no eligible config")

    # 4. robustness on the chosen config
    tc = simulate(D, c, strat); tcs = stressed(D, c, strat)
    nud = []
    keys = ["stop", "tgt", "range"] + (["vol"] if c["vol"] else []) + (["span"] if c["trend"] else []) + ["wend"]
    for k in keys:
        for f in (0.9, 1.1):
            cc = dict(c)
            if k == "vol": cc["vol"] = (c["vol"][0], round(c["vol"][1] * f, 3))
            elif k == "span": cc["span"] = int(round(c["span"] * f))
            elif k == "wend": cc["wend"] = int(round(590 + (c["wend"] - 590) * f))   # window length +-10%
            else: cc[k] = c[k] * f
            t = simulate(D, cc, strat)
            m = metrics(t, U)
            nud.append(dict(param=k, factor=f, value=jcfg(cc)[k], in_sample=m))
            print(f"  nudge {k} x{f}: {fmt(m)}")
    ls = {"long": metrics(tc[tc.side > 0], U), "short": metrics(tc[tc.side < 0], U)}
    res["robustness"] = dict(config_label=chosen["label"], in_sample=metrics(tc, U), stress_2tick=metrics(tcs, U),
                             stress_per_year=per_year(tcs, U), per_year=per_year(tc, U), nudges=nud, long_short=ls)
    print("  chosen IS   :", fmt(res["robustness"]["in_sample"]))
    print("  chosen 2tick:", fmt(res["robustness"]["stress_2tick"]))
    for y, m in res["robustness"]["per_year"].items(): print(f"   {y}: {fmt(m)}")
    print("  long :", fmt(ls["long"])); print("  short:", fmt(ls["short"]))

    # 5. validation gate
    gate = (not flagged) and wf_mean is not None and wf_mean >= 1.0
    res["validation_gate"] = dict(rule="chosen meets trade floor and mean(2023, 2024) Sharpe >= 1.0",
                                  test_mean_sharpe=wf_mean, passed=bool(gate))
    if gate:
        rv = pd.concat([raw, load_ohlcv("data/validation/mnq_1m.parquet")]).sort_index()   # in-sample = warm-up
        UV = uniform_days(rv, *VA); DV = prep(rv, *VA)
        tv = simulate(DV, c, strat); tvs = stressed(DV, c, strat)
        res["validation"] = dict(metrics=metrics(tv, UV), stress_2tick=metrics(tvs, UV))
        print("VALIDATION:", fmt(res["validation"]["metrics"])); print("VALIDATION 2tick:", fmt(res["validation"]["stress_2tick"]))
    else:
        res["validation"] = None
        print(f"VALIDATION NOT RUN: gate failed (flagged={flagged}, test mean Sharpe={wf_mean})")

    out = OUTDIR / f"refine_sharpe_results_{strat}.json"
    out.write_text(json.dumps(res, indent=1, default=str))
    # combined file (both studies) as the brief asks
    comb = OUTDIR / "refine_sharpe_results.json"
    allr = json.loads(comb.read_text()) if comb.exists() else {}
    allr[strat] = res; allr["holdout"] = "untouched"
    comb.write_text(json.dumps(allr, indent=1, default=str))
    print("wrote", out, "and", comb)


if __name__ == "__main__":
    s = sys.argv[1] if len(sys.argv) > 1 else "orb_atr"
    assert s in ("orb_atr", "orb_fixed")
    main(s)
