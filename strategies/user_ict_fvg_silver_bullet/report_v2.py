"""Pipeline-format report for ICT Silver Bullet NY v2 (AM only) -> reports/ + cockpit Backtest tab.

python strategies/user_ict_fvg_silver_bullet/report_v2.py [--cockpit docs/orb_cockpit.html]

Runs backtest_v2 on in-sample and validation (holdout locked), converts the trades to the pipeline's
TradeResult so the standard metrics, project sizing ($ columns: min($150, floor/12), max 3 MNQ), Monte Carlo
and validation gate apply. The random baseline is copied from the cockpit's current report (same splits).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import backtest_v2 as v2  # noqa: E402
from brooks.backtest.metrics import chart_data, monthly, slices, summarize  # noqa: E402
from brooks.backtest.pipeline import REPORTS, gate, write_report  # noqa: E402
from brooks.backtest.simulator import TradeResult  # noqa: E402
from brooks.config import load_params  # noqa: E402
from brooks.data.loader import load_ohlcv  # noqa: E402
from brooks.risk.mffu import Trade, monte_carlo  # noqa: E402

NAME = "ICT_SB_NY_V2_AM"


def to_results(tr: list[dict], m1: pd.DataFrame) -> list[TradeResult]:
    out = []
    for t in tr:
        d, e, x, risk = t["side"], t["entry"], t["exit"], t["risk_usd"] / (t["n"] * v2.PV)
        seg = m1[(m1.index >= t["entry_t"]) & (m1.index <= t["exit_t"])]
        mae = max(0.0, float(((e - seg.low.min()) if d > 0 else (seg.high.max() - e)))) if len(seg) else 0.0
        pts = (x - e) * d
        out.append(TradeResult(setup=NAME, direction=d, signal_ts=t["entry_t"], entry_ts=t["entry_t"].floor("5min"),
                               exit_ts=t["exit_t"].floor("5min"), fill=e, exit=x, risk_pts=risk, pnl_pts=pts, mae_pts=mae,
                               r_gross=pts / risk, r_net=(pts * v2.PV - v2.COMM) / (risk * v2.PV),
                               exit_reason=t["why"], regime=t["window"], trading_date=t["date"],
                               entry_time=t["entry_t"], exit_time=t["exit_t"],
                               hold_min=(t["exit_t"] - t["entry_t"]).total_seconds() / 60, resolved_1m=True))
    return out


def split_rep(split, p, base_rep):
    raw = load_ohlcv(f"data/{split}/mnq_1m.parquet")
    news = pd.read_csv("config/news_calendar.csv")
    nts = [pd.Timestamp(x).tz_convert(v2.ET) for x in news[news.event.isin(["FOMC", "NFP", "CPI"])].ts]
    m1, m5, m15 = v2.prep(raw)
    v2.COUNT.clear()
    tr, days = v2.run(m1, m5, m15, nts, v2.BASE)
    n_setups = v2.COUNT["setups"]
    st, _ = v2.run(m1, m5, m15, nts, dict(v2.BASE, slip_ticks=2))
    R, RS = to_results(tr, m1), to_results(st, m1)
    s = {"is_baseline": False, "setups_detected": n_setups, "setups_kept": len(R),
         "rejected": {"limit not filled": n_setups - len(R)},
         "variants": {"fixed": {"base": summarize(R, p, days), "stress": summarize(RS, p, days),
                                "drop_top2": summarize(R, p, days, drop_top=2)}},
         "monthly": monthly(R, p), "slices": slices(R), "charts": chart_data(R)}
    by_day: dict = {}
    for t in R:
        by_day.setdefault(t.trading_date, []).append(Trade(0, t.pnl_pts, t.risk_pts, t.mae_pts))
    dl = [by_day[k] for k in sorted(by_day)] + [[] for _ in range(max(0, days - len(by_day)))]
    s["mc"] = {m: monte_carlo(dl, p, mode=m) for m in ("normal", "recovery")}
    b = base_rep["splits"][split]
    return {"split": split, "from": b["from"], "to": b["to"], "rth_days": days, "exit_mode": "fixed",
            "strategies": {NAME: s, **{k: v for k, v in b["strategies"].items() if v["is_baseline"]}}}


if __name__ == "__main__":
    ck = sys.argv[sys.argv.index("--cockpit") + 1] if "--cockpit" in sys.argv else None
    p = load_params()
    html = open(ck or "docs/orb_cockpit.html").read()
    mt = re.search(r"window\.BTR=/\*BTR\*/(.*?)/\*BTR\*/;", html, re.S)
    base_rep = json.loads(mt.group(1))
    reps = {s: split_rep(s, p, base_rep) for s in ("in_sample", "validation")}
    h = hashlib.sha1(json.dumps(v2.BASE, sort_keys=True).encode()).hexdigest()[:12]
    meta = {"kind": "validation", "rule_version": f"{p['version']} + candidate ICT SB NY v2 AM (not in rulebook)",
            "config_hash": h, "frozen": False, "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "data_split": p["data_split"], "exit_mode": "fixed", "strategies_enabled": [NAME, "RANDOM_BASELINE"]}
    rep = {"meta": meta, "splits": reps}
    rep["gate"] = gate("validation", reps, p)
    j, hh = write_report(rep, "ict_sb_v2_am")
    print("report:", j, hh)
    for sp in reps:
        b = reps[sp]["strategies"][NAME]["variants"]["fixed"]["base"]
        print(sp, {k: b.get(k) for k in ("n", "win_rate", "exp_R", "pf", "total_usd", "max_dd_usd", "exits")})
    print(json.dumps(rep["gate"], indent=1, default=str))
    if ck:
        data = json.dumps(rep, default=str, separators=(",", ":")).replace("</", "<\\/")
        html = html[:mt.start(1)] + data + html[mt.end(1):]
        open(ck, "w").write(html)
        print("cockpit updated:", ck)
