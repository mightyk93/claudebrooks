"""Uniform cross-strategy metrics table (for the dashboard). Research only; no rule is changed.

For every strategy already tested, regenerate the trade list of its HEADLINE configuration (the one its
README / docs/evidence_log.md reports as the main result) by importing the original research code, then
compute one set of metrics per split. Writes strategy_metrics.json next to this file (aggregates only).

Splits: data/in_sample (2021-2024) and data/validation (2025-01 .. 2026-06). Validation is computed ONLY for
strategies the evidence log says were already run on validation. data/holdout/ is never touched (the loader
also refuses it).

Run from anywhere:  python strategies/_cross_strategy/metrics/strategy_metrics.py
"""
from __future__ import annotations

import contextlib
import copy
import datetime as dt
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)                                   # original scripts use repo-relative paths
sys.path.insert(0, str(ROOT / "src"))

from brooks.config import load_params  # noqa: E402
from brooks.data.loader import load_ohlcv, resample, tag_sessions  # noqa: E402
from brooks.data.calendars import load_news, load_early_closes  # noqa: E402
from brooks.detectors import h2l2_breakout, wedge, failed_breakout, opening_range, ema_trap  # noqa: E402
from brooks.features.core import build_features  # noqa: E402
from brooks.backtest.filters import apply_filters  # noqa: E402
from brooks.backtest.simulator import simulate, summarize  # noqa: E402
from brooks.risk.sizing import contracts  # noqa: E402

ET = "America/New_York"
OUT = Path(__file__).resolve().parent / "strategy_metrics.json"
IS = (dt.date(2021, 1, 1), dt.date(2024, 12, 31))
VA = (dt.date(2025, 1, 1), dt.date(2026, 6, 30))


def _load_module(path: str, name: str):
    """Import a research script by file path (names like 11_playbook_backtest are not importable)."""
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


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


# ----------------------------------------------------------------------------- data
RAW = {"in_sample": load_ohlcv("data/in_sample/mnq_1m.parquet"),
       "validation": load_ohlcv("data/validation/mnq_1m.parquet")}


def rth_days(split: str) -> list:
    """Uniform day universe: weekday trading dates (18:00 ET roll) with >= 1 RTH bar (09:30-16:00 ET)."""
    raw = RAW[split]
    et = raw.index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960)
    td = pd.Series((et[sel] + pd.Timedelta(hours=6)).date).unique()
    lo, hi = IS if split == "in_sample" else VA
    return sorted(d for d in td if lo <= d <= hi and d.weekday() < 5)


DAYS = {s: rth_days(s) for s in RAW}


# ----------------------------------------------------------------------------- metrics
def metrics(t: pd.DataFrame, split: str) -> dict:
    """t: one row per closed trade in time order, columns date (ET trading date) and usd (net $)."""
    days = DAYS[split]
    usd = t.usd.to_numpy(float)
    n = len(usd)
    wins, losses = usd[usd > 0], usd[usd <= 0]
    eq = np.r_[0.0, np.cumsum(usd)]
    daily = t.groupby("date").usd.sum()
    extra = sorted(set(daily.index) - set(days))
    daily = daily.reindex(sorted(set(days) | set(daily.index)), fill_value=0.0)
    sd = daily.std(ddof=1)
    gl = -usd[usd < 0].sum()
    return dict(
        trades=int(n), days=len(days),
        win_rate=round(float((usd > 0).mean()), 4) if n else None,
        avg_pnl_usd=round(float(usd.mean()), 2) if n else None,
        worst_trade_usd=round(float(usd.min()), 2) if n else None,
        best_trade_usd=round(float(usd.max()), 2) if n else None,
        max_dd_usd=round(float((eq - np.maximum.accumulate(eq)).min()), 2),
        rr=round(float(wins.mean() / abs(losses.mean())), 3) if len(wins) and len(losses) and losses.mean() else None,
        sharpe=round(float(daily.mean() / sd * np.sqrt(252)), 3) if sd > 0 else None,
        sortino=(round(float(daily.mean() / np.sqrt((np.minimum(daily, 0) ** 2).mean()) * np.sqrt(252)), 3)
                 if (daily < 0).any() else None),
        calmar=(round(float(daily.mean() * 252 / abs((eq - np.maximum.accumulate(eq)).min())), 3)
                if (eq - np.maximum.accumulate(eq)).min() < 0 else None),
        trades_per_week=round(n / len(days) * 5, 3),
        total_usd=round(float(usd.sum()), 2),
        pf=round(float(usd[usd > 0].sum() / gl), 3) if gl > 0 else None,
        **({"trade_days_outside_universe": len(extra)} if extra else {}),
    )


# ----------------------------------------------------------------------------- playbook (ORB / VWAP)
P11 = _load_module("strategies/playbook_shared/11_playbook_backtest.py", "11_playbook_backtest")
M12 = _load_module("strategies/playbook_shared/12_playbook_v2_management.py", "12_playbook_v2_management")
B13 = _load_module("strategies/playbook_shared/13_orb_atr.py", "13_orb_atr")
B15 = _load_module("strategies/playbook_shared/15_orb_fade_v09.py", "15_orb_fade_v09")
B16 = _load_module("strategies/playbook_shared/16_orb_fade_refine.py", "16_orb_fade_refine")
B17 = _load_module("strategies/playbook_shared/17_midday_consolidation.py", "17_midday_consolidation")
_news = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
FOMC = {pd.Timestamp(x).tz_convert(ET).date() for x, e in zip(_news.ts, _news.event) if e.startswith("FOMC")}


def playbook_raw(split):
    if split == "validation":   # same warm-up as scripts 11/12
        return pd.concat([RAW["in_sample"].iloc[-20000:], RAW["validation"]]).sort_index()
    return RAW["in_sample"]


def _pb_frame(t, days):
    t = t.rename(columns={"td": "date"})
    return t[["date", "usd"]].reset_index(drop=True), len(days)


def run_orb_atr(split, risk=125.0):
    """13_orb_atr.py CANDIDATE: range .27 / stop .08 / target .16 / BE .08 ATR, size min(3, $risk / stop$)."""
    B13.RISK = risk
    try:
        t, days = B13.backtest(playbook_raw(split), *(IS if split == "in_sample" else VA), FOMC, 0.27, 0.08, 0.16, 0.08)
    finally:
        P11.ORB_MAX = 65.0       # 13 mutates the shared module's range filter per day; restore it
        B13.RISK = 125.0
    return _pb_frame(t, days)


def run_midday(split):
    """17_midday_consolidation.py candidate (rules v0.12 midday_box): 11:00-12:00 box <= 0.20 ATR, first 5m close
    outside 12:00-15:00, market next bar, stop 1 tick beyond the box, target 1.5x stop, 1 MNQ ($175 cap)."""
    rth, atr = B15.prep(RAW[split]); news, fomc = B15.news_times()
    days = [d for d in sorted(set(rth.index.date)) if np.isfinite(atr.get(d, np.nan))]
    P = dict(B17.BASE, w=0.20, loc="none", stop="box", tgt="k", k=1.5, sig_end=900)
    t = B17.run(B17.prep_days(rth, atr, news, fomc), P)
    return t[["date", "usd"]].reset_index(drop=True), len(days)


def run_orb_fade(split):
    """16_orb_fade_refine.py V11 (rules v0.11): 09:30-10:00 range, push >= 0.06 ATR then 5m close back inside -> fade,
    limit at 65% of the body, stop 0.02 ATR beyond the push extreme, target 1.5x stop, no BE, 1 MNQ (skip if > $175)."""
    rth, atr = B15.prep(RAW[split]); news, fomc = B15.news_times()
    days = [d for d in sorted(set(rth.index.date)) if np.isfinite(atr.get(d, np.nan))]
    t = B16.run(B16.prep_days(rth, atr, news, fomc, range_end=B16.V11["range_end"]), B16.V11)
    return t[["date", "usd"]].reset_index(drop=True), len(days)


def run_orb_fixed(split):
    """12_playbook_v2_management.py: 'ORB 3 MNQ + BE + kill (no probe)', ORB A 20/40, v2 day rule."""
    P11.ORB_MAX = 65.0
    spec = [dict(setup="orbA", S=20, T=40, m=dict(mode="v2", probe=False))]
    t, days = M12.backtest(playbook_raw(split), spec, *(IS if split == "in_sample" else VA), FOMC, "v2")
    return _pb_frame(t, days)


def run_vwap(split):
    """11_playbook_backtest.py 'vwap 15/30': stop max(15, beyond candle), skip > 20, target 30, 3 MNQ."""
    P11.ORB_MAX = 65.0
    cfg = dict(name="vwap 15/30", setup="vwap", S=15, T=30, fixed=False)
    t, days = P11.backtest(playbook_raw(split), [cfg], *(IS if split == "in_sample" else VA), FOMC)
    t = t[~t.skipped]
    return _pb_frame(t, days)


# ----------------------------------------------------------------------------- ICT FVG silver bullet
ICT = _load_module("strategies/user_ict_fvg_silver_bullet/backtest.py", "ict_fvg_sb_backtest")


def run_ict(split):
    """backtest.py BASE (hash db9c0b156c)."""
    news = pd.read_csv("config/news_calendar.csv")
    news = news[news.event.isin(["FOMC", "NFP", "CPI"])]
    news_ts = [pd.Timestamp(x).tz_convert(ET) for x in news.ts]
    m1, m5, m15 = ICT.prep(RAW[split])
    tr, days = ICT.run(m1, m5, m15, news_ts, ICT.BASE)
    t = pd.DataFrame(tr)
    t["date"] = pd.to_datetime(t.entry_t.astype(str).str[:10]).dt.date
    t = t.rename(columns={"pnl": "usd"})
    return t[["date", "usd"]].reset_index(drop=True), days


# ----------------------------------------------------------------------------- Drat / TRAMA
D08 = _load_module("strategies/drat_trama_shared/08_trama_feasibility.py", "08_trama_feasibility")
D09 = _load_module("strategies/drat_trama_shared/09_trama_filter_ob_liquidity.py", "09_trama_filter_ob_liquidity")
D10 = _load_module("strategies/drat_trama_shared/10_b200_validation.py", "10_b200_validation")


def run_drat_a(split):
    """08 evaluate('A HA-doji 1min', setup_a): same day limits and $125-risk sizing, returning the trade list."""
    d = D08.prep(RAW["in_sample"])
    rows = []
    for side, dd in ((1, d), (-1, D08.mirror(d))):
        tr = [D08.trama(dd["c"], n) for n in (20, 50, 200)]
        for i, pnl, risk, j in D08.setup_a(dd, tr):
            rows.append(dict(i=i, j=j, side=side, pnl=pnl, risk=risk, date=dd["tdate"][i]))
    t = pd.DataFrame(rows).sort_values("i")
    keep, last_j, day, n, losses = [], -1, None, 0, 0          # verbatim from 08 evaluate()
    for r in t.itertuples():
        if r.date != day: day, n, losses = r.date, 0, 0
        if r.i <= last_j or n >= 2 or losses >= 2: continue
        keep.append(r.Index); last_j = r.j; n += 1; losses += r.pnl <= 0
    t = t.loc[keep].copy()
    t["qty"] = np.minimum(30, np.floor(125 / ((t.risk + 0.5) * D08.PV)))
    t = t[t.qty >= 1]
    t["usd"] = t.qty * (t.pnl * D08.PV - D08.COMM)
    t["r_net"] = (t.pnl * D08.PV - D08.COMM) / (t.risk * D08.PV)
    days = pd.Series(d["tdate"][(d["mins"] >= 570) & (d["mins"] < 960)]).nunique()
    return t[["date", "usd", "r_net"]].reset_index(drop=True), days


_DB = {}


def _drat_b_trades():
    if "b" not in _DB:   # 10_b200_validation.py: indicators on in-sample + validation joined (causal warm-up)
        d = D08.prep(resample(pd.concat([RAW["in_sample"], RAW["validation"]]).sort_index(), "5min"))
        _DB["b"] = (d, D10.trades(d, lambda dd, tr: D09.setup_b_filtered(dd, tr, "above")))
    return _DB["b"]


def _drat_days(d, lo, hi):
    rth = (d["mins"] >= 570) & (d["mins"] < 960)
    return len([x for x in set(d["tdate"][rth]) if lo <= x <= hi])


def run_drat_b(split, sizer="flat10"):
    """B + close > TRAMA200, 5m, fixed 10 MNQ (10_b200_validation.py score(..., 'flat10'))."""
    d, tb = _drat_b_trades()
    lo, hi = IS if split == "in_sample" else VA
    t = quiet(D10.score, "B200", tb, d, D10.SIZERS[sizer], lo, hi)
    return t[["date", "usd"]].reset_index(drop=True), _drat_days(d, lo, hi)


def run_drat_c(split):
    """C2 SSL sweep + OB (last down candle) + TRAMA20, 5m, fixed 10 MNQ (09 'C2 ... 5min'), in-sample."""
    d = D08.prep(resample(RAW["in_sample"], "5min"))
    tc = D10.trades(d, lambda dd, tr: D09.setup_c(dd, tr, True, 288, 5))
    t = quiet(D10.score, "C2", tc, d, D10.SIZERS["flat10"], *IS)
    return t[["date", "usd"]].reset_index(drop=True), _drat_days(d, *IS)


# ----------------------------------------------------------------------------- Brooks (src/brooks)
PARAMS = load_params()
NEWS, EARLY = load_news(), load_early_closes()
_BF = {}
BROOKS_RISK_USD = float(PARAMS["sizing"]["default_risk"])     # $125, rulebook §5 sizing


def _brooks_data(split):
    if split not in _BF:
        m5 = tag_sessions(resample(RAW[split], "5min"))
        _BF[split] = (m5, build_features(m5, PARAMS))
    return _BF[split]


def run_brooks(split, detect, target_r, window_end="11:30"):
    """Same pipeline as strategies/*/research: detect -> apply_filters -> simulate (fixed target_r).
    $ per trade = qty * (pnl_pts * $2 - $1.20), qty = sizing.contracts($125, stop pts) (min 1 so every R trade counts)."""
    m5, f = _brooks_data(split)
    q = copy.deepcopy(PARAMS)
    q["filters"]["window_end_et"] = window_end
    q["orders"]["target_r"] = target_r
    st, _ = apply_filters(detect(m5, q), f, q, NEWS)
    tr = simulate(st, f, q, news=NEWS, early_close=EARLY)
    pv, comm = q["instrument"]["point_value"], q["costs"]["commission_rt"]
    rows = []
    for x in tr:
        n_raw = contracts(q, BROOKS_RISK_USD, x.risk_pts)
        qty = max(1, n_raw)
        rows.append(dict(date=x.trading_date, usd=qty * (x.pnl_pts * pv - comm), r_net=x.r_net, qty=qty, forced=n_raw < 1))
    t = pd.DataFrame(rows, columns=["date", "usd", "r_net", "qty", "forced"])
    days = m5[m5.session == "rth"].trading_date.nunique()
    return t, days, summarize(tr)


# ----------------------------------------------------------------------------- strategy table
# doc: headline numbers as written in the README / evidence log (used for the reproduction check).
STRATS = [
    dict(key="midday_box", name="Midday box breakout (experimental)", source="User playbook", status="Paper (failed validation)",
         config="Box 11:00-12:00 <= 0.20 ATR; first 5m close outside 12:00-15:00 -> market next bar; stop 1 tick beyond the box, "
                "target 1.5x stop; 1 MNQ, skip if > $175; one per day",
         run=run_midday, val=True,
         doc={"in_sample": dict(trades=124, usd_per_day=1.30, max_dd_usd=-517),
              "validation": dict(trades=61, usd_per_day=-4.06, max_dd_usd=-1720)}),
    dict(key="orb_atr", name="ORB 15m range, ATR version (v0.8)", source="User playbook", status="Superseded by v0.9",
         config="Opening range 09:30-09:45; range <= 0.27 daily ATR(14); 5m close beyond, next open; stop 0.08 ATR, "
                "target 0.16 ATR, BE at +0.08 ATR, 15-min kill; size min(3, $175/stop) (v0.8 paper risk); 1 win / 2 losses / -$240 per day",
         run=lambda sp: run_orb_atr(sp, risk=175.0), val=False,
         doc={"in_sample": dict(trades=491, win_rate=0.267, usd_per_day=-2.66, max_dd_usd=-4142)}),
    dict(key="orb_fade", name="ORB fade v0.11 (09:30-10:00 range)", source="User playbook", status="Paper trading",
         config="Range 09:30-10:00; push >= 0.06 ATR beyond, first 5m close back inside (by 13:00) -> fade; limit at 65% of "
                "that bar's body, cancel 15 min; stop 0.02 ATR beyond the push extreme (skip if < 0.05 or > 0.30 ATR), "
                "target 1.5x stop, no BE; 1 MNQ, skip if > $175; 1 win / 2 losses / -$240 per day",
         run=run_orb_fade, val=True,
         doc={"in_sample": dict(trades=465, usd_per_day=-0.77, max_dd_usd=-2211),
              "validation": dict(trades=171, usd_per_day=-4.20, max_dd_usd=-2381)}),
    dict(key="orb_fixed", name="ORB fixed points + BE + kill", source="User playbook", status="Break-even",
         config="ORB option A, range <= 65 pts, stop 20 / target 40 pts, 3 MNQ, BE at +20, 15-min kill; "
                "1 win and done, lock at -$120 or 3 losses",
         run=run_orb_fixed, val=True,
         doc={"in_sample": dict(trades=412, win_rate=0.301, usd_per_day=3.21, max_dd_usd=-1616),
              "validation": dict(trades=48, win_rate=0.271, total_usd=-3, max_dd_usd=-670)}),
    dict(key="vwap_ema21", name="VWAP + 21 EMA pullback", source="User playbook", status="No edge",
         config="Entries 10:00-14:00; 15m bias vs VWAP + EMA21 slope; 5m dip into EMA21/VWAP zone; "
                "stop max(15, beyond candle), skip > 20; target 30 pts; 3 MNQ; 1 win / 2 losses",
         run=run_vwap, val=False,
         doc={"in_sample": dict(trades=1130, win_rate=0.310, avg_pnl_usd=-15.3, usd_per_day=-17.4, max_dd_usd=-17494)}),
    dict(key="ict_fvg_sb", name="ICT FVG Silver Bullet", source="User strategy", status="Rejected",
         config="BASE (hash db9c0b156c): sweep of London/pre-market/RTH pools -> MSS -> FVG >= 4 pts, limit at FVG edge, "
                "stop beyond sweep, 2R target, BE at 1R, 3-bar chop exit; size min(3, $200/stop)",
         run=run_ict, val=True,
         doc={"in_sample": dict(trades=313, win_rate=0.38, avg_pnl_usd=-12.8, total_usd=-4000, pf=0.78, max_dd_usd=-4212),
              "validation": dict(trades=107, win_rate=0.36, avg_pnl_usd=-19.0, total_usd=-2029, pf=0.73, max_dd_usd=-2961)}),
    dict(key="drat_a", name="Drat A: Heikin-Ashi doji reversal", source="Drat PDF", status="No edge",
         config="1m; >= 3 of 4 HA candles against then HA doji; stop-entry beyond doji; target nearest TRAMA 20/50/200; "
                "size floor($125/risk), max 30 MNQ; max 2 trades / 2 losses per day",
         run=run_drat_a, val=False,
         doc={"in_sample": dict(trades_per_day=1.99, win_rate=0.537, avg_r=-0.17, usd_per_day=-35)}),
    dict(key="drat_b", name="Drat B: TRAMA quick reversal + 200 TRAMA filter", source="Drat PDF",
         status="Failed validation",
         config="5m; >= 6 closes below TRAMA20 then close above, TRAMA50 10-60 pts away, close > TRAMA200; "
                "TP TRAMA50, stop 12-bar low, 12-bar time exit; fixed 10 MNQ",
         run=run_drat_b, val=True,
         doc={"in_sample": dict(trades=130, win_rate=0.708, avg_pnl_usd=48, max_dd_usd=-3666, worst_trade_usd=-2047),
              "validation": dict(trades=51, win_rate=0.647, avg_pnl_usd=-156, max_dd_usd=-12406, worst_trade_usd=-4342)}),
    dict(key="drat_c", name="Drat C: SSL sweep + order block + TRAMA20", source="Drat PDF", status="No edge",
         config="5m; C2: SSL sweep with sweep low inside a bullish OB (last down candle), then close above TRAMA20 "
                "within 6 bars; stop sweep low, target TRAMA50 else BSL, 2 h exit; fixed 10 MNQ",
         run=run_drat_c, val=False,
         doc={"in_sample": dict(trades_per_day=0.30, win_rate=0.584, avg_pnl_usd=-29, usd_per_day=-9, max_dd_usd=-15396)}),
    dict(key="brooks_s1", name="S1 H2/L2 pullback after breakout", source="Brooks", status="Too rare",
         config="Rules v0.4 (C4 stop, 2 h exit, scratch rule); 09:30-11:30; 3R target", detect=h2l2_breakout.detect,
         target_r=3.0, val=True,
         doc={"in_sample": dict(trades=9, win_rate=0.56, avg_r=0.78), "validation": dict(trades=3, win_rate=0.67, avg_r=0.84)}),
    dict(key="brooks_s2", name="S2 wedge reversal", source="Brooks", status="Paused",
         config="Rules v0.5 wedge detector (3 pushes); 09:30-11:30; 3R target", detect=wedge.detect, target_r=3.0, val=True,
         doc={"in_sample": dict(trades=171, win_rate=0.23, avg_r=-0.285), "validation": dict(trades=48, win_rate=0.21, avg_r=-0.245)}),
    dict(key="brooks_s3", name="S3 failed breakout", source="Brooks", status="No edge",
         config="09:30-11:30; 3R target (params default)", detect=failed_breakout.detect, target_r=3.0, val=False,
         doc={"in_sample": dict(trades=433, win_rate=0.25, avg_r=-0.15)}),
    dict(key="brooks_or1", name="OR1 opening reversal at a key level", source="Brooks", status="Failed validation",
         config="First hour reversal at a key low/high; 09:30-11:30; 1.5R target", detect=opening_range.detect_or1,
         target_r=1.5, val=True,
         doc={"in_sample": dict(trades=11, win_rate=0.55, avg_r=0.33), "validation": dict(trades=7, win_rate=0.29, avg_r=-0.32)}),
    dict(key="brooks_or2", name="OR2 opening-range breakout pullback", source="Brooks", status="Rejected",
         config="30-min opening range, breakout by 11:00, pullback entry; 09:30-11:30; 2R target",
         detect=opening_range.detect_or2, target_r=2.0, val=True,
         doc={"in_sample": dict(win_rate=0.35, avg_r=-0.03), "validation": dict(trades=44, win_rate=0.30, avg_r=-0.24)}),
    dict(key="brooks_s4", name="S4 EMA20 second-leg trap", source="Brooks", status="Failed validation",
         config="09:30-11:30; 1.5R target", detect=ema_trap.detect, target_r=1.5, val=True,
         doc={"in_sample": dict(trades=39, win_rate=0.56, avg_r=0.37), "validation": dict(trades=20, win_rate=0.35, avg_r=-0.15)}),
]


def check(doc: dict, got: dict) -> list[str]:
    """Relative differences > 5% between regenerated and documented headline numbers."""
    out = []
    for k, v in doc.items():
        g = got.get(k)
        if g is None:
            continue
        # tiny documented values (e.g. -$3 total) are compared in absolute terms
        tol = max(0.05 * abs(v), {"win_rate": 0.005, "avg_r": 0.01, "usd_per_day": 0.05, "total_usd": 25,
                                  "trades_per_day": 0.005}.get(k, 0.5))
        if abs(g - v) > tol:
            out.append(f"{k}: doc {v} vs regenerated {round(g, 3)}")
    return out


def main():
    rows = []
    for s in STRATS:
        rec = {k: s[k] for k in ("key", "name", "source", "status", "config")}
        rec["reproduced"] = True
        rec["check"] = {}
        for split in ("in_sample", "validation"):
            if split == "validation" and not s["val"]:
                rec["validation"] = None
                continue
            print(f"[{s['key']}] {split} ...", flush=True)
            got_extra = {}
            if "detect" in s:
                t, sdays, sm = run_brooks(split, s["detect"], s["target_r"])
                got_extra = dict(avg_r=sm.get("exp_R"), forced_min_qty=int(t.forced.sum()))
            else:
                t, sdays = s["run"](split)
                if "r_net" in t:
                    got_extra = dict(avg_r=float(t.r_net.mean()))
            m = metrics(t, split)
            if "avg_r" in got_extra and got_extra["avg_r"] is not None:
                m["avg_r"] = round(got_extra["avg_r"], 4)
            if got_extra.get("forced_min_qty"):
                m["trades_sized_up_to_1"] = got_extra["forced_min_qty"]
            m["script_days"] = int(sdays)
            rec[split] = m
            cmp = dict(m, usd_per_day=m["total_usd"] / sdays, trades_per_day=m["trades"] / sdays)
            mism = check(s["doc"].get(split, {}), cmp)
            rec["check"][split] = {"doc": s["doc"].get(split, {}), "mismatches_gt_5pct": mism}
            print(f"   {m}\n   mismatches: {mism}", flush=True)
        rows.append(rec)
    # side note for orb_atr: the original $125 risk cap (v0.6 headline) on the same rules
    t, sdays = run_orb_atr("in_sample", risk=125.0)
    m125 = metrics(t, "in_sample"); m125["script_days"] = int(sdays)
    next(r for r in rows if r["key"] == "orb_atr")["note_v06_risk125_in_sample"] = m125
    # side note for drat_b: the 'cap15_2mnq' sizing tier (10 MNQ if stop <= 15 pts, else 2 MNQ)
    next(r for r in rows if r["key"] == "drat_b")["note_cap15_2mnq"] = {sp: metrics(run_drat_b(sp, "cap15_2mnq")[0], sp) for sp in ("in_sample", "validation")}
    out = dict(generated=dt.date.today().isoformat(), holdout="untouched",
               day_universe={s: len(v) for s, v in DAYS.items()},
               strategies=rows)
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
