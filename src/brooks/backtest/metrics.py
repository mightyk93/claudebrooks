"""Backtest metrics (docs/backtest.md §5). Pure functions over TradeResult lists. Rules v0.13."""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from brooks.risk.sizing import Sizer


def _dd(cum: np.ndarray) -> np.ndarray:
    """Underwater curve (<= 0) of a cumulative series that starts at 0."""
    peak = np.maximum.accumulate(np.r_[0.0, cum])[1:]
    return cum - peak


def _streak(rs) -> int:
    best = cur = 0
    for r in rs:
        cur = cur + 1 if r < 0 else 0
        best = max(best, cur)
    return best


def linreg(x, y) -> dict:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.ptp(x) == 0:
        return {"slope": None, "intercept": None, "r2": None}
    b, a = np.polyfit(x, y, 1)
    yhat = a + b * x
    ss = ((y - y.mean()) ** 2).sum()
    return {"slope": float(b), "intercept": float(a), "r2": float(1 - ((y - yhat) ** 2).sum() / ss) if ss > 0 else None}


def dollars(trades, p: dict, mode: str = "normal") -> tuple[list[float], list[int], int]:
    """$ P&L per trade with deterministic sizing on a running Pro 50K account (EOD trailing floor).
    A breach resets the account (counted). Returns (usd per trade, contracts, breaches)."""
    m, pv, comm = p["mffu_pro50k"], p["instrument"]["point_value"], p["costs"]["commission_rt"]
    cap = m["max_micros_eval"] if mode == "recovery" else p["sizing"]["max_contracts"]
    bal = peak = float(m["start_balance"])
    floor, sizer, breaches, last_day = peak - m["max_loss_eod"], Sizer(p, mode), 0, None
    usd, ns = [], []
    for t in sorted(trades, key=lambda t: t.entry_ts):
        if last_day is not None and t.trading_date != last_day:   # end of the previous day
            peak = max(peak, bal); floor = peak - m["max_loss_eod"]
        last_day = t.trading_date
        n = min(sizer.size(t.risk_pts, bal - floor), cap)
        pnl = n * (t.pnl_pts * pv - comm)
        if n and bal - n * t.mae_pts * pv <= floor:
            pnl = floor - bal          # intraday breach at the floor
        bal += pnl
        sizer.update(pnl) if n else sizer.shadow(t.pnl_pts * pv - comm)
        usd.append(float(pnl)); ns.append(int(n))
        if bal <= floor:
            breaches += 1
            bal = peak = float(m["start_balance"]); floor = peak - m["max_loss_eod"]; sizer = Sizer(p, mode)
    return usd, ns, breaches


def summarize(trades, p: dict | None = None, n_days: int | None = None, drop_top: int = 0) -> dict:
    """Aggregate stats. drop_top removes the N best trades (outlier test). $ stats need p (normal sizing)."""
    if not trades:
        return {"n": 0}
    tr = sorted(trades, key=lambda t: t.entry_ts)
    if drop_top:
        best = sorted(range(len(tr)), key=lambda i: tr[i].r_net)[-drop_top:] if len(tr) > drop_top else range(len(tr))
        drop = set(best)
        tr = [t for i, t in enumerate(tr) if i not in drop]
    if not tr:
        return {"n": 0}
    r = np.array([t.r_net for t in tr]); rg = np.array([t.r_gross for t in tr])
    hold = np.array([t.hold_min for t in tr])
    wins, losses = r[r > 0], r[r < 0]
    cum = np.cumsum(r)
    out = {
        "n": int(len(r)), "win_rate": float((r > 0).mean()),
        "exp_R": float(r.mean()), "exp_R_gross": float(rg.mean()),
        "total_R": float(r.sum()), "total_R_gross": float(rg.sum()),
        "pf": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() < 0 else None,
        "avg_win_R": float(wins.mean()) if len(wins) else None,
        "avg_loss_R": float(losses.mean()) if len(losses) else None,
        "max_loss_streak": _streak(r), "max_dd_R": float(_dd(cum).min()),
        "sharpe_trade": float(r.mean() / r.std(ddof=1)) if len(r) > 2 and r.std(ddof=1) > 0 else None,
        "hold_min_avg": float(hold.mean()), "hold_min_median": float(np.median(hold)),
        "resolved_1m": int(sum(t.resolved_1m for t in tr)),
        "exits": dict(sorted(_count(t.exit_reason for t in tr).items())),
        "median_R_trim2": float(np.median(np.sort(r)[2:-2])) if len(r) > 4 else None,   # drop best 2 + worst 2
    }
    if p:
        out["mean_usd_1c"] = float(np.mean([t.pnl_pts * p["instrument"]["point_value"] - p["costs"]["commission_rt"] for t in tr]))
    if n_days:   # daily Sharpe on net R (1R per trade), no-trade days count as 0, annualised x sqrt(252)
        daily = defaultdict(float)
        for t in tr:
            daily[t.trading_date] += t.r_net
        x = np.array(list(daily.values()) + [0.0] * max(0, n_days - len(daily)))
        out["sharpe_daily"] = float(x.mean() / x.std(ddof=1) * math.sqrt(252)) if x.std(ddof=1) > 0 else None
        out["trades_per_day"] = len(tr) / n_days
    if p is not None:
        usd, ns, breaches = dollars(tr, p)
        cu = np.cumsum(usd)
        out.update(total_usd=float(cu[-1]), max_dd_usd=float(_dd(cu).min()), breaches=breaches,
                   avg_contracts=float(np.mean(ns)), skipped_size0=int(sum(n == 0 for n in ns)))

    return out


def _count(it) -> dict:
    c: dict = {}
    for k in it:
        c[k] = c.get(k, 0) + 1
    return c


def monthly(trades, p: dict) -> list[dict]:
    tr = sorted(trades, key=lambda t: t.entry_ts)
    usd, _, _ = dollars(tr, p)
    rows: dict = {}
    for t, u in zip(tr, usd):
        k = f"{t.trading_date:%Y-%m}"
        r = rows.setdefault(k, {"month": k, "n": 0, "wins": 0, "net_R": 0.0, "usd": 0.0, "hold": 0.0})
        r["n"] += 1; r["wins"] += t.r_net > 0; r["net_R"] += t.r_net; r["usd"] += u; r["hold"] += t.hold_min
    out = []
    for k in sorted(rows):
        r = rows[k]
        out.append({"month": k, "n": r["n"], "win_rate": r["wins"] / r["n"], "net_R": round(r["net_R"], 3),
                    "exp_R": round(r["net_R"] / r["n"], 3), "usd": round(r["usd"], 2), "hold_min_avg": round(r["hold"] / r["n"], 1)})
    return out


def slices(trades) -> dict:
    def by(key):
        g = defaultdict(list)
        for t in trades:
            g[key(t)].append(t.r_net)
        return [{"key": str(k), "n": len(v), "exp_R": float(np.mean(v)), "win_rate": float(np.mean(np.array(v) > 0))}
                for k, v in sorted(g.items(), key=lambda kv: str(kv[0]))]
    htf = lambda t: "with HTF" if t.htf_bias * t.direction > 0 else ("against HTF" if t.htf_bias * t.direction < 0 else "HTF flat")
    return {"setup": by(lambda t: t.setup), "regime": by(lambda t: t.regime), "htf": by(htf),
            "side": by(lambda t: "long" if t.direction == 1 else "short"), "exit": by(lambda t: t.exit_reason)}


def _thin(a, n=1500):
    a = list(a)
    if len(a) <= n:
        return a
    step = len(a) / n
    return [a[int(i * step)] for i in range(n)] + [a[-1]]


def _hist(x, bins):
    c, e = np.histogram(x, bins=bins)
    return {"edges": [float(v) for v in e], "counts": c.tolist()}


def chart_data(trades) -> dict:
    """Series for the report charts (rendered by report_template.html and the cockpit Backtest tab)."""
    if not trades:
        return {}
    tr = sorted(trades, key=lambda t: t.entry_ts)
    r = np.array([t.r_net for t in tr]); hold = np.array([t.hold_min for t in tr])
    cum = np.cumsum(r); x = np.arange(1, len(r) + 1)
    lo, hi = math.floor(min(r.min(), -1.5) * 2) / 2, math.ceil(max(r.max(), 1.5) * 2) / 2
    hmax = max(5.0, float(np.percentile(hold, 99)))
    return {
        "equity": _thin([round(v, 3) for v in cum]), "equity_reg": linreg(x, cum), "n": len(r),
        # worst open R of each trade on its own (capped at the stop; the realised loss if slippage made it worse)
        "trade_dd": _thin([round(min(-min(t.mae_pts, t.risk_pts) / t.risk_pts, t.r_net, 0.0), 3) for t in tr]),
        "drawdown": _thin([round(v, 3) for v in _dd(cum)]),
        "r_hist": {**_hist(r, np.arange(lo, hi + 0.25, 0.25)), "mean": float(r.mean()), "std": float(r.std(ddof=1)) if len(r) > 1 else 0.0},
        "hold_hist": _hist(np.clip(hold, 0, hmax), np.linspace(0, hmax, 25)),
        "scatter": _thin([[round(h, 1), round(v, 3)] for h, v in zip(hold, r)], 1200),
        "scatter_reg": linreg(hold, r),
    }
