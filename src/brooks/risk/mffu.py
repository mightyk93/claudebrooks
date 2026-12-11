"""MFFU Pro 50K evaluation simulator (EOD trailing drawdown) + Monte Carlo.

Verify every rule against MFFU's help centre before going live — rules change.
Modelled: EOD trailing floor, intraday breach (via per-trade MAE), profit target,
min days, 50% consistency. Not modelled: news blackout (handled upstream),
payouts, live-account floor lock.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from brooks.risk.sizing import contracts, risk_budget


@dataclass
class Trade:
    day: int
    pnl_pts: float     # per contract, after slippage, before commission
    risk_pts: float    # planned stop distance
    mae_pts: float     # max adverse excursion per contract (>= 0)


def simulate_eval(trades: list[Trade], p: dict, max_days: int = 60) -> dict:
    m, pv, comm = p["mffu_pro50k"], p["instrument"]["point_value"], p["costs"]["commission_rt"]
    bal = peak_eod = float(m["start_balance"])
    floor = peak_eod - m["max_loss_eod"]
    target = m["start_balance"] + m["profit_target"]
    consec, day_pnl, days_traded = 0, {}, set()
    by_day: dict[int, list[Trade]] = {}
    for t in trades:
        by_day.setdefault(t.day, []).append(t)
    for d in range(max_days):
        for t in by_day.get(d, []):
            n = contracts(p, risk_budget(p, consec, bal - floor), t.risk_pts)
            if n == 0:
                continue
            if bal - n * t.mae_pts * pv <= floor:  # intraday breach
                return {"status": "fail", "day": d, "balance": floor}
            pnl = n * (t.pnl_pts * pv - comm)
            bal += pnl
            day_pnl[d] = day_pnl.get(d, 0.0) + pnl
            days_traded.add(d)
            consec = consec + 1 if pnl < 0 else 0
            if bal <= floor:
                return {"status": "fail", "day": d, "balance": bal}
        # end of day
        peak_eod = max(peak_eod, bal)
        floor = peak_eod - m["max_loss_eod"]
        profit = bal - m["start_balance"]
        if bal >= target and len(days_traded) >= m["min_days"]:
            best = max(day_pnl.values())
            if best <= m["consistency_pct"] * profit:
                return {"status": "pass", "day": d, "balance": bal}
    return {"status": "timeout", "day": max_days, "balance": bal}


def monte_carlo(trades: list[Trade], p: dict, n_paths: int = 5000, trades_per_day: float = 1.0,
                max_days: int = 60, seed: int = 0) -> dict:
    """Bootstrap actual per-trade results into random evaluation paths."""
    if not trades:
        return {"pass": 0.0, "fail": 0.0, "timeout": 1.0}
    rng = np.random.default_rng(seed)
    counts = {"pass": 0, "fail": 0, "timeout": 0}
    for _ in range(n_paths):
        path = []
        for d in range(max_days):
            for _ in range(rng.poisson(trades_per_day)):
                t = trades[rng.integers(len(trades))]
                path.append(Trade(d, t.pnl_pts, t.risk_pts, t.mae_pts))
        counts[simulate_eval(path, p, max_days)["status"]] += 1
    return {k: v / n_paths for k, v in counts.items()}
