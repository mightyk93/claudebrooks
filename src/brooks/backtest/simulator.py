"""Bar-based trade simulator. Rulebook §4 (orders/exits) and §6 (daily limits). Rules v0.13.

Conservative fill assumptions:
- Entry stop fills at max(entry, bar open) + slippage.
- Stop and target touched in one 5m bar (or the entry bar): the bar's 1m bars are replayed in
  order (orders.intrabar_resolution = 1min). Stop and target in the SAME 1m bar, or no 1m data:
  the stop is assumed first.
- Targets need a trade THROUGH the price (high > target for longs).
- Stops fill at min(stop, bar open) - slippage (gaps hurt).
- Scale mode: after the 1R scale-out the stop moves to fill + round-turn cost (commission +
  stop slippage, rounded up to the tick), so a breakeven exit nets about zero.
Results are per contract; sizing is applied later (risk/sizing.py, risk/mffu.py).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup

ET = "America/New_York"
M1 = pd.Timedelta(minutes=1)


@dataclass
class TradeResult:
    setup: str
    direction: int
    signal_ts: pd.Timestamp
    entry_ts: pd.Timestamp   # open time of the 5m bar that filled
    exit_ts: pd.Timestamp    # open time of the 5m bar that exited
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
    htf_bias: float = 0.0
    entry_time: pd.Timestamp | None = None   # best estimate of the fill time (1m bar open when known)
    exit_time: pd.Timestamp | None = None    # best estimate of the exit time (end of the exit bar)
    hold_min: float = 0.0                    # exit_time - entry_time, minutes
    resolved_1m: bool = False                # a 1m replay decided the exit


def be_buffer_pts(p: dict) -> float:
    """Round-turn cost in points (commission + base stop slippage), rounded UP to the tick."""
    tick, pv, c = p["instrument"]["tick_size"], p["instrument"]["point_value"], p["costs"]
    pts = c["commission_rt"] / pv + c["slippage_ticks_stop"] * tick
    return math.ceil(pts / tick - 1e-9) * tick


def simulate(setups: list[Setup], f: pd.DataFrame, p: dict, mode: str | None = None,
             slip_ticks: int | None = None, news: pd.DataFrame | None = None,
             early_close: dict | None = None, m1: pd.DataFrame | None = None) -> list[TradeResult]:
    """mode: 'fixed' (all at target_r) or 'scale' (half at scale_out_r, BE stop + cost buffer, rest at
    target_r / measured move). Default = params orders.exit_mode. m1: 1-minute OHLC (UTC bar-open index)
    used to resolve bars where the order of stop / target touches matters."""
    od, fl, cst = p["orders"], p["filters"], p["costs"]
    mode = mode or od.get("exit_mode", "fixed")
    tick, pv = p["instrument"]["tick_size"], p["instrument"]["point_value"]
    slip = (cst["slippage_ticks_stop"] if slip_ticks is None else slip_ticks) * tick
    be_buf = be_buffer_pts(p) if od.get("be_cost_buffer", True) else 0.0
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

    use_1m = m1 is not None and len(m1) and od.get("intrabar_resolution", "1min") == "1min"
    if use_1m:
        m1 = m1.sort_index()
        mO, mH, mL = (m1[c].to_numpy() for c in ("open", "high", "low"))
        m_idx = m1.index
        lo_ix = m_idx.searchsorted(f.index)
        hi_ix = m_idx.searchsorted(f.index + bar)

    out: list[TradeResult] = []
    busy_until = -1
    day_trades: dict = {}
    day_losses: dict = {}
    from brooks.detectors import PARAM_BLOCK          # late import (detectors import this module's deps)
    for s in sorted(setups, key=lambda x: x.signal_idx):
        i, d = s.signal_idx, s.direction
        blk_p = p.get(PARAM_BLOCK.get(s.setup, ""), {})
        order = (s.info or {}).get("order", "stop")
        s_tstop = pd.Timestamp(blk_p["time_stop_et"]).time() if blk_p.get("time_stop_et") else t_stop
        day = tdate[i]
        if i < busy_until or day_trades.get(day, 0) >= fl["max_trades_per_day"] or day_losses.get(day, 0) >= fl["max_losses_per_day"]:
            continue
        # --- entry
        j_fill = None
        for j in range(i + 1, min(i + 1 + blk_p.get("entry_cancel_bars", od["entry_cancel_bars"]), len(f))):
            if tdate[j] != day:
                break
            if order == "market" or (order == "stop" and ((d == 1 and H[j] >= s.entry) or (d == -1 and L[j] <= s.entry))) \
                    or (order == "limit" and ((d == 1 and L[j] <= s.entry) or (d == -1 and H[j] >= s.entry))):
                j_fill = j
                break
        if j_fill is None:
            continue
        j = j_fill
        if order == "market":
            fill = O[j] + d * slip
        elif order == "limit":   # limit: no slippage, filled at the limit or better on a gap
            fill = min(s.entry, O[j]) if d == 1 else max(s.entry, O[j])
        else:
            fill = (max(s.entry, O[j]) + slip) if d == 1 else (min(s.entry, O[j]) - slip)
        entry_time = f.index[j]
        m_start = None   # first 1m row of the fill bar to replay from
        if use_1m and hi_ix[j] > lo_ix[j] and order != "market":
            for q in range(lo_ix[j], hi_ix[j]):
                if order == "limit":
                    if (d == 1 and mL[q] <= s.entry) or (d == -1 and mH[q] >= s.entry):
                        fill = min(s.entry, mO[q]) if d == 1 else max(s.entry, mO[q])
                        entry_time, m_start = m_idx[q], q
                        break
                    continue
                if (d == 1 and mH[q] >= s.entry) or (d == -1 and mL[q] <= s.entry):
                    fill = (max(s.entry, mO[q]) + slip) if d == 1 else (min(s.entry, mO[q]) - slip)
                    entry_time, m_start = m_idx[q], q
                    break
        risk = s.risk_pts
        st = {"stop": s.stop, "half": False, "realized": 0.0, "left": 1.0, "tbe": None}
        inf = s.info or {}
        be_min = inf["be_after_min"] if "be_after_min" in inf else blk_p.get("be_after_min")   # v0.17: a setup may override
        be_at = entry_time + pd.Timedelta(minutes=be_min) if be_min else None
        be_lvl = fill + d * be_buf
        risk = abs(fill - s.stop) if order in ("market", "limit") else risk   # R from the actual fill for non-stop entries
        if risk <= 0 or d * (fill - s.stop) <= 0:
            continue
        tgt = (fill if order in ("market", "limit") else s.entry) + d * inf.get("target_r", blk_p.get("target_r", od["target_r"])) * risk
        if mode == "scale" and s.mm_target is not None and d * (s.mm_target - s.entry) > risk:
            tgt = s.mm_target
        t1 = s.entry + d * od["scale_out_r"] * risk

        def step(o, h, l):
            """One bar, stop first. Returns (reason, px) on exit, else None. Mutates st."""
            if (l <= st["stop"]) if d == 1 else (h >= st["stop"]):
                px = (min(st["stop"], o) - slip) if d == 1 else (max(st["stop"], o) + slip)
                return ("time_be" if st["tbe"] == "stop" else "breakeven" if st["half"] else "stop"), px
            if st["tbe"] == "limit" and ((h >= be_lvl) if d == 1 else (l <= be_lvl)):
                return "time_be", (max(be_lvl, o) if d == 1 else min(be_lvl, o))
            if mode == "scale" and not st["half"] and ((h > t1) if d == 1 else (l < t1)):
                st["realized"] += 0.5 * d * (t1 - fill)
                st.update(half=True, left=0.5, stop=fill + d * be_buf)
            if (h > tgt) if d == 1 else (l < tgt):
                return "target", tgt
            return None

        def touches(h, l):
            n = int((l <= st["stop"]) if d == 1 else (h >= st["stop"]))
            n += int((h > tgt) if d == 1 else (l < tgt))
            if st["tbe"] == "limit":
                n += int((h >= be_lvl) if d == 1 else (l <= be_lvl))
            if mode == "scale" and not st["half"]:
                n += int((h > t1) if d == 1 else (l < t1))
            return n

        mae = 0.0
        reason, exit_px, k, exit_time, resolved = "eod", C[-1], len(f) - 1, None, False
        for k in range(j, len(f)):
            mae = max(mae, d * (fill - (L[k] if d == 1 else H[k])))
            # forced exits at bar open: next session or news blackout
            if tdate[k] != day:
                reason, exit_px, exit_time = "session_end", O[k], f.index[k]; break
            if ev is not None and ((ev > f.index[k] - blk) & (ev <= f.index[k] + bar + blk)).any():
                reason, exit_px, exit_time = "news_flat", O[k], f.index[k]; break
            if be_at is not None and st["tbe"] is None and f.index[k] >= be_at:
                # v0.13.5 time breakeven: open >= be_after_min -> exit at fill + cost buffer. In profit: stop there;
                # under water: a resting exit at that level (scratch on the way back), the original stop stays.
                if d * (O[k] - be_lvl) > 0:
                    st["tbe"], st["stop"] = "stop", be_lvl
                else:
                    st["tbe"] = "limit"
            res = None
            sub = use_1m and hi_ix[k] > lo_ix[k] and (k == j or touches(H[k], L[k]) >= 2)
            if sub:
                q0 = m_start if (k == j and m_start is not None) else lo_ix[k]
                for q in range(q0, hi_ix[k]):
                    res = step(mO[q], mH[q], mL[q])
                    if res:
                        exit_time, resolved = m_idx[q] + M1, True
                        break
            else:
                res = step(O[k], H[k], L[k])
                if res:
                    exit_time = f.index[k] + bar
            if res:
                reason, exit_px = res
                break
            ct = close_et[k].time()
            if ct >= s_tstop or ct >= early_flat.get(day, t_flat):
                reason, exit_px, exit_time = "time_stop", C[k], f.index[k] + bar; break
        if exit_time is None:
            exit_time = f.index[k] + bar
        pnl = st["realized"] + st["left"] * d * (exit_px - fill)
        r_gross = pnl / risk
        r_net = r_gross - cst["commission_rt"] / (risk * pv)
        hold = max(0.0, (exit_time - entry_time).total_seconds() / 60.0)
        out.append(TradeResult(s.setup, d, s.signal_ts, f.index[j], f.index[k], float(fill), float(exit_px),
                               float(risk), float(pnl), float(mae), float(r_gross), float(r_net), reason,
                               s.regime, day, float(s.htf_bias), entry_time, exit_time, hold, resolved))
        busy_until = k + 1
        day_trades[day] = day_trades.get(day, 0) + 1
        if r_net < 0:
            day_losses[day] = day_losses.get(day, 0) + 1
    return out
