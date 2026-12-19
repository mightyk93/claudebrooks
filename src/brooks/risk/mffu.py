"""MFFU Pro 50K evaluation simulator (EOD trailing drawdown) + block-bootstrap Monte Carlo.

Rules from MFFU's help centre (checked 2026-12-16; verify again before going live):
EOD trailing $2,000 floor (open losses during the day count), $3,000 target, 2 min days,
50% consistency (not a breach: needs more days), 30 micros max in the evaluation.
The floor locks at $50,100 only after the first payout, so it is NOT locked here (stricter).
Also modelled: stop for the day at +day_profit_stop_usd. News blackout is handled upstream.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from brooks.risk.sizing import Sizer


@dataclass
class Trade:
    day: int
    pnl_pts: float     # per contract, after slippage, before commission
    risk_pts: float    # planned stop distance
    mae_pts: float     # max adverse excursion per contract (>= 0)


def simulate_eval(trades: list[Trade], p: dict, max_days: int | None = None, mode: str = "normal") -> dict:
    m, pv, comm = p["mffu_pro50k"], p["instrument"]["point_value"], p["costs"]["commission_rt"]
    max_days = p["monte_carlo"]["max_days"] if max_days is None else max_days
    cap = m["max_micros_eval"]
    bal = peak_eod = float(m["start_balance"])
    floor = peak_eod - m["max_loss_eod"]
    target = m["start_balance"] + m["profit_target"]
    sizer = Sizer(p, mode)
    day_pnl, days_traded = {}, set()
    by_day: dict[int, list[Trade]] = {}
    for t in trades:
        by_day.setdefault(t.day, []).append(t)
    for d in range(max_days):
        for t in by_day.get(d, []):
            if day_pnl.get(d, 0.0) >= m["day_profit_stop_usd"]:
                break
            n = min(sizer.size(t.risk_pts, bal - floor), cap)
            if n == 0:
                sizer.shadow(t.pnl_pts * pv - comm)
                continue
            if bal - n * t.mae_pts * pv <= floor:  # intraday breach
                return {"status": "fail", "day": d + 1, "balance": floor}
            pnl = n * (t.pnl_pts * pv - comm)
            bal += pnl
            day_pnl[d] = day_pnl.get(d, 0.0) + pnl
            days_traded.add(d)
            sizer.update(pnl)
            if bal <= floor:
                return {"status": "fail", "day": d + 1, "balance": bal}
        # end of day
        peak_eod = max(peak_eod, bal)
        floor = peak_eod - m["max_loss_eod"]
        profit = bal - m["start_balance"]
        if bal >= target and len(days_traded) >= m["min_days"] and max(day_pnl.values()) <= m["consistency_pct"] * profit:
            return {"status": "pass", "day": d + 1, "balance": bal}
    return {"status": "timeout", "day": max_days, "balance": bal}


def monte_carlo(days: list[list[Trade]], p: dict, mode: str = "normal", n_paths: int | None = None,
                block_days: int | None = None, max_days: int | None = None, seed: int | None = None) -> dict:
    """Block bootstrap: paths are built from runs of `block_days` consecutive real trading days
    (no-trade days included), so trade frequency and streaks are kept."""
    mc = p["monte_carlo"]
    n_paths = mc["paths"] if n_paths is None else n_paths
    block = mc["block_days"] if block_days is None else block_days
    max_days = mc["max_days"] if max_days is None else max_days
    rng = np.random.default_rng(mc["seed"] if seed is None else seed)
    if not days or not any(days):
        return {"mode": mode, "paths": n_paths, "pass": 0.0, "fail": 0.0, "timeout": 1.0,
                "median_days_to_pass": None, "median_days_to_fail": None, "days_to_pass": []}
    nd = len(days)
    counts = {"pass": 0, "fail": 0, "timeout": 0}
    dtp, dtf = [], []
    for _ in range(n_paths):
        path, d = [], 0
        while d < max_days:
            s = int(rng.integers(nd))
            for k in range(block):
                if d >= max_days:
                    break
                path.extend(Trade(d, t.pnl_pts, t.risk_pts, t.mae_pts) for t in days[(s + k) % nd])
                d += 1
        r = simulate_eval(path, p, max_days, mode)
        counts[r["status"]] += 1
        (dtp if r["status"] == "pass" else dtf if r["status"] == "fail" else []).append(r["day"])
    out = {"mode": mode, "paths": n_paths, "block_days": block, "max_days": max_days}
    out.update({k: v / n_paths for k, v in counts.items()})
    out["median_days_to_pass"] = float(np.median(dtp)) if dtp else None
    out["days_to_pass"] = np.bincount(dtp, minlength=max_days + 1)[1:].tolist() if dtp else []
    out["median_days_to_fail"] = float(np.median(dtf)) if dtf else None
    return out
