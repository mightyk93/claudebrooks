"""Bar-based trade simulator. Rulebook §4 (orders/exits) and §6 (daily limits).

Conservative fill assumptions:
- Entry stop fills at max(entry, bar open) + slippage.
- If stop and target are both touched in one bar, the stop is assumed first.
- Targets need a trade THROUGH the price (high > target for longs).
- Stops fill at min(stop, bar open) - slippage (gaps hurt).
Results are per contract; sizing is applied later (risk/mffu.py).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup

ET = "America/New_York"
SETUP_PARAM_BLOCK = {"S1_H2L2": "s1_h2l2", "S2_WEDGE": "s2_wedge", "S3_FAILED_BO": "s3_failed_bo",
    "OR1_OPEN_REVERSAL": "or1_open_reversal", "OR2_BO_PULLBACK": "or2_bo_pullback"}


@dataclass
class TradeResult:
    setup: str
    direction: int
    signal_ts: pd.Timestamp
    entry_ts: pd.Timestamp
    exit_ts: pd.Timestamp
    fill: float
    exit: float
    risk_pts: float
    pnl_pts: float      # per contract after slippage, before commission
    mae_pts: float
    r_gross: float
    r_net: float        # after commission
    exit_reason: str
    regime: str
    trading_date: object


def simulate(setups: list[Setup], f: pd.DataFrame, p: dict, mode: str = "fixed",
             slip_ticks: int | None = None, news: pd.DataFrame | None = None,
             early_close: dict | None = None) -> list[TradeResult]:
    """mode: 'fixed' (all at target_r) or 'scale' (half at 1R, BE stop, rest at target_r / measured move)."""
    od, fl, cst = p["orders"], p["filters"], p["costs"]
    tick, pv = p["instrument"]["tick_size"], p["instrument"]["point_value"]
    slip = (cst["slippage_ticks_stop"] if slip_ticks is None else slip_ticks) * tick
    O, H, L, C = (f[c].to_numpy() for c in ("open", "high", "low", "close"))
    bar = f.index.to_series().diff().median()
    close_et = (f.index + bar).tz_convert(ET)
    t_stop, t_flat = pd.Timestamp(od["time_stop_et"]).time(), pd.Timestamp(fl["flat_by_et"]).time()
    # early-close days: flat the same number of minutes before the close as flat_by_et is before 16:00
    flat_gap = pd.Timestamp("16:00") - pd.Timestamp(fl["flat_by_et"])
    early_flat = {d: (pd.Timestamp.combine(d, t) - flat_gap).time() for d, t in (early_close or {}).items()}
    tdate = (f.index.tz_convert(ET) + pd.Timedelta(hours=6)).date
    ev = pd.DatetimeIndex(news["ts"]) if news is not None and len(news) else None
    blk = pd.Timedelta(minutes=fl["news_blackout_min"])

    out: list[TradeResult] = []
    busy_until = -1
    day_trades: dict = {}
    day_losses: dict = {}
    for s in sorted(setups, key=lambda x: x.signal_idx):
        i, d = s.signal_idx, s.direction
        day = tdate[i]
        if i < busy_until or day_trades.get(day, 0) >= fl["max_trades_per_day"] or day_losses.get(day, 0) >= fl["max_losses_per_day"]:
            continue
        # --- entry
        j_fill = None
        for j in range(i + 1, min(i + 1 + od["entry_cancel_bars"], len(f))):
            if tdate[j] != day:
                break
            if (d == 1 and H[j] >= s.entry) or (d == -1 and L[j] <= s.entry):
                j_fill = j
                break
        if j_fill is None:
            continue
        j = j_fill
        fill = (max(s.entry, O[j]) + slip) if d == 1 else (min(s.entry, O[j]) - slip)
        risk = s.risk_pts
        stop = s.stop
        sx = p.get(SETUP_PARAM_BLOCK.get(s.setup, ""), {}) or {}
        tgt_dist = od["target_r"] * risk
        if sx.get("tp_cap_atr") is not None:   # take profit earlier if N x ATR comes before target_r
            tgt_dist = min(tgt_dist, sx["tp_cap_atr"] * s.atr)
        if sx.get("tp_cap_pts") is not None:
            tgt_dist = min(tgt_dist, sx["tp_cap_pts"])
        tgt = s.entry + d * tgt_dist
        if mode == "scale" and s.mm_target is not None and d * (s.mm_target - s.entry) > risk:
            tgt = s.mm_target
        t1 = s.entry + d * od["scale_out_r"] * risk
        half_done, realized, size_left = False, 0.0, 1.0
        mae = 0.0
        reason, exit_px, k = "eod", C[-1], len(f) - 1
        # setup-specific exits (rulebook §4b): params under the setup's block, null = off
        te, be_n, be_off = sx.get("time_exit_bars"), sx.get("be_after_closes"), sx.get("be_offset_pts") or 0.0
        n_under, scratch_px, k_scratch = 0, None, -1
        for k in range(j, len(f)):
            mae = max(mae, d * (fill - (L[k] if d == 1 else H[k])))
            # forced exits at bar open: news blackout or next day
            if tdate[k] != day:
                reason, exit_px = "session_end", O[k]; break
            if ev is not None and ((ev > f.index[k] - blk) & (ev <= f.index[k] + bar + blk)).any():
                reason, exit_px = "news_flat", O[k]; break
            hit_stop = (L[k] <= stop) if d == 1 else (H[k] >= stop)
            if hit_stop:
                px = (min(stop, O[k]) - slip) if d == 1 else (max(stop, O[k]) + slip)
                reason, exit_px = ("breakeven" if half_done else "stop"), px; break
            if mode == "scale" and not half_done and ((H[k] > t1) if d == 1 else (L[k] < t1)):
                realized += 0.5 * d * (t1 - fill)
                half_done, size_left, stop = True, 0.5, fill
            if (H[k] > tgt) if d == 1 else (L[k] < tgt):
                reason, exit_px = "target", tgt; break
            if scratch_px is not None and k > k_scratch and ((H[k] > scratch_px) if d == 1 else (L[k] < scratch_px)):
                reason, exit_px = "scratch_be", scratch_px; break
            if be_n is not None and scratch_px is None and min(s.stop, s.entry) < C[k] < max(s.stop, s.entry):
                n_under += 1
                if n_under > be_n:   # stalled under water: exit at entry + offset when price comes back
                    scratch_px, k_scratch = s.entry + d * be_off, k
            if te is not None and k - j + 1 >= te:
                reason, exit_px = "time_exit", C[k]; break
            ct = close_et[k].time()
            if ct >= t_stop or ct >= early_flat.get(day, t_flat):
                reason, exit_px = "time_stop", C[k]; break
        pnl = realized + size_left * d * (exit_px - fill)
        r_gross = pnl / risk
        r_net = r_gross - cst["commission_rt"] / (risk * pv)
        out.append(TradeResult(s.setup, d, s.signal_ts, f.index[j], f.index[k], float(fill), float(exit_px),
                               float(risk), float(pnl), float(mae), float(r_gross), float(r_net), reason,
                               s.regime, day))
        busy_until = k + 1
        day_trades[day] = day_trades.get(day, 0) + 1
        if r_net < 0:
            day_losses[day] = day_losses.get(day, 0) + 1
    return out


def summarize(trades: list[TradeResult], drop_top: int = 0) -> dict:
    if not trades:
        return {"n": 0}
    r = np.array(sorted([t.r_net for t in trades]))
    if drop_top:
        r = r[:-drop_top] if len(r) > drop_top else r[:0]
    if len(r) == 0:
        return {"n": 0}
    wins = r > 0
    streak = cur = 0
    for t in trades:
        cur = cur + 1 if t.r_net < 0 else 0
        streak = max(streak, cur)
    return {"n": int(len(r)), "win_rate": float(wins.mean()), "exp_R": float(r.mean()),
            "total_R": float(r.sum()), "max_loss_streak": int(streak)}
