"""Paper-trading ORB fade advisor (ARCHIVED; rules v0.11, `orb_atr` in archive/paper/params_v0_12.yaml). Deterministic.
A human places every order. Reference mechanics: strategies/playbook_shared/16_orb_fade_refine.py (config V10).

Input: OHLC bars CSV (1-min or 5-min; TradingView/Tradovate export). Time column: unix seconds (UTC), ISO with
offset, or naive (treated as America/New_York). Bars still forming at `now` are dropped (closed bars only).
Every threshold comes from params["orb_atr"]; only instrument constants (tick, $/pt, commission) live here.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

ET = "America/New_York"
TICK, PV, COMM = 0.25, 2.0, 1.20        # MNQ instrument constants
BAR = pd.Timedelta(minutes=5)


def load_bars(path: str, now: pd.Timestamp | None = None) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next(c for c in ("ts", "time", "datetime", "timestamp", "date") if c in df.columns)
    t = df[tcol]
    if pd.api.types.is_numeric_dtype(t):
        idx = pd.to_datetime(t, unit="s", utc=True)
    else:
        idx = pd.to_datetime(t)
        idx = idx.dt.tz_localize(ET) if idx.dt.tz is None else idx
        idx = idx.dt.tz_convert("UTC")
    df = df.set_index(idx)[["open", "high", "low", "close"]].astype(float).sort_index()
    df.index.name = "ts"
    step = df.index.to_series().diff().median()
    now = now or pd.Timestamp.now(tz="UTC")
    if step < BAR:
        df = df[df.index + step <= now]                                 # drop the forming 1m bar
        df = df.resample("5min", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return df[df.index + BAR <= now]                                    # closed 5m bars only


def _hm(s: str) -> int:
    h, m = s.split(":"); return int(h) * 60 + int(m)


def _tf(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _q(x: float) -> float:
    return round(x / TICK) * TICK


def _out(pts: float) -> float:
    """Round a distance OUT (away from entry) to the tick."""
    return float(np.ceil(round(pts / TICK, 9)) * TICK)


def daily_atr(b5: pd.DataFrame, today: dt.date, n: int) -> float | None:
    """Mean true range of the prior n completed RTH sessions (today's bars never used)."""
    et = b5.index.tz_convert(ET); m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960) & (et.date < today)
    g = b5[sel].groupby(et[sel].date).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    if len(g) < n + 1: return None
    pc = g.c.shift()
    tr = np.maximum(g.h - g.l, np.maximum((g.h - pc).abs(), (g.l - pc).abs()))
    return float(tr.iloc[-n:].mean())


@dataclass
class Signal:
    side: int                         # +1 LONG (swept below, reclaimed), -1 SHORT (swept above, reclaimed)
    reclaim_close: pd.Timestamp       # close time of the reclaim bar (UTC)
    bar_open: float
    bar_close: float
    sweep_ext: float                  # highest high (short) / lowest low (long) from the first sweep bar to the reclaim bar
    limit: float
    stop: float
    target: float
    stop_pts: float                   # entry -> stop, rounded out to the tick
    target_pts: float
    qty: int
    cancel_at: pd.Timestamp           # limit cancel time (UTC)
    skip: str | None = None           # reason the setup is not traded (stop too close / too wide / size 0)
    order_status: str = "pending"     # pending | traded_through | cancelled_target | expired | skipped (5m-bar estimate)


@dataclass
class Plan:
    date: dt.date
    atr: float
    status: str = "no_range_yet"      # no_range_yet | waiting | signal | no_signal_window_closed
    orh: float | None = None
    orl: float | None = None
    signals: list[Signal] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def last(self) -> Signal | None:
        return self.signals[-1] if self.signals else None


def size(stop_pts: float, o: dict) -> int:
    return int(min(o["max_contracts"], np.floor(o["risk_usd"] / (stop_pts * PV)))) if stop_pts > 0 else 0


def target_from(side: int, entry: float, stop: float, o: dict) -> float:
    """Target = target_x_stop x the stop distance from entry, rounded out to the tick."""
    return entry + side * _out(o["target_x_stop"] * abs(entry - stop))


def levels(side: int, bar_open: float, bar_close: float, sweep_ext: float, atr: float, o: dict) -> dict:
    """Limit / stop / target / size for a reclaim bar (side = trade direction) and the skip reason, if any."""
    ent = _q(bar_close - side * o["entry_body_frac"] * abs(bar_open - bar_close))
    sd = _out((sweep_ext - side * o["stop_buffer_atr"] * atr - ent) * -side)      # entry -> beyond-extreme stop
    stop = ent - side * sd
    tgt = target_from(side, ent, stop, o)
    qty, skip = size(sd, o), None
    if sd < o["stop_min_atr"] * atr:
        skip = f"stop {sd:.2f} pts < {o['stop_min_atr']:g} ATR ({o['stop_min_atr'] * atr:.2f} pts): entry at/beyond the sweep extreme"
    elif sd > o["stop_max_atr"] * atr:
        skip = f"stop {sd:.2f} pts > {o['stop_max_atr']:g} ATR ({o['stop_max_atr'] * atr:.2f} pts): too wide"
    elif qty < 1:
        skip = f"size 0: stop ${sd * PV:.0f} > risk ${o['risk_usd']:.0f}"
    return dict(limit=ent, stop=stop, target=tgt, stop_pts=sd, target_pts=abs(tgt - ent), qty=qty, skip=skip)


def _order_status(sig: Signal, after: pd.DataFrame) -> tuple[str, int | None]:
    """Estimate from closed 5m bars after the reclaim bar (target-first check, like the backtest).
    Returns (status, position in `after` of the deciding bar)."""
    for k in range(len(after)):
        if after.index[k] >= sig.cancel_at: break
        b = after.iloc[k]
        if (sig.side < 0 and b.low <= sig.target) or (sig.side > 0 and b.high >= sig.target):
            return "cancelled_target", k
        if (sig.side < 0 and b.high >= sig.limit + TICK) or (sig.side > 0 and b.low <= sig.limit - TICK):
            return "traded_through", k
    if len(after) and after.index[-1] + BAR >= sig.cancel_at:
        return "expired", None
    return "pending", None


def _walk(bars: pd.DataFrame, side: int, stop: float, target: float) -> tuple[str, int | None]:
    """Walk closed 5m bars from the fill bar: on the fill bar only the stop counts; then stop before target
    (target must trade through by a tick), like the backtest. No breakeven move.
    Returns (event 'stop'|'target'|'open', bar position)."""
    for i in range(len(bars)):
        b = bars.iloc[i]
        if (side > 0 and b.low <= stop) or (side < 0 and b.high >= stop):
            return "stop", i
        if i == 0: continue
        if (side > 0 and b.high >= target + TICK) or (side < 0 and b.low <= target - TICK):
            return "target", i
    return "open", None


def plan_today(b5: pd.DataFrame, today: dt.date, p: dict, atr: float | None = None, fomc: bool = False) -> Plan:
    """b5 must hold CLOSED 5m bars only (load_bars does this)."""
    o = p["orb_atr"]
    atr = atr or daily_atr(b5, today, o["atr_sessions"])
    if atr is None:
        raise ValueError(f"Need {o['atr_sessions'] + 1}+ prior RTH sessions in the file, or pass --atr")
    if o.get("max_range_atr"):
        raise ValueError("max_range_atr is set in params but v0.11 has no range-width skip; update orb.py with the rule")
    if o.get("breakeven_at_r") or o.get("kill_stale_bars") or o.get("stop_mode") != "sweep_extreme":
        raise ValueError("params orb_atr has a breakeven / stale-bar exit or a stop mode v0.11 does not have; update orb.py")
    pl = Plan(today, atr)
    et = b5.index.tz_convert(ET); m = et.hour * 60 + et.minute
    rs, re_, last = _hm(o["range_start_et"]), _hm(o["range_end_et"]), _hm(o["last_signal_close_et"])
    day = b5[(et.date == today) & (m >= rs) & (m < 960)]
    dm = np.array([x.hour * 60 + x.minute for x in day.index.tz_convert(ET)], dtype=int)
    if not dm.size or dm.max() < re_ - 5:                     # last range bar (10:05) not closed yet
        return pl
    r = day[dm < re_]
    pl.orh, pl.orl = float(r.high.max()), float(r.low.min())
    pl.status = "waiting"
    if fomc:
        pl.notes.append(f"FOMC day: no entries after {o['fomc_no_entry_after_et']}, flat by {o['fomc_flat_et']}.")
    sweep = o["min_sweep_atr"] * atr - 1e-9                    # "at least" (tolerance for float noise only)
    armed = {1: False, -1: False}                              # 1 = swept above the range (-> short)
    ext = {1: -np.inf, -1: np.inf}                             # sweep extreme since the side armed
    busy_until = None                                          # earlier order/position blocks new ones
    wins = losses = 0
    for j in np.flatnonzero(dm >= re_):
        close_m = dm[j] + 5
        if close_m > last: break
        if wins >= 1 or losses >= o["max_losses_per_day"]: break
        b = day.iloc[j]
        if b.high - pl.orh >= sweep: armed[1] = True
        if pl.orl - b.low >= sweep: armed[-1] = True
        if armed[1]: ext[1] = max(ext[1], float(b.high))
        if armed[-1]: ext[-1] = min(ext[-1], float(b.low))
        if not (pl.orl < b.close < pl.orh) or not (armed[1] or armed[-1]):
            continue
        both, up, sweep_ext = armed[1] and armed[-1], armed[1], ext[1] if armed[1] else ext[-1]
        armed = {1: False, -1: False}                          # a side re-arms only after a new sweep
        ext = {1: -np.inf, -1: np.inf}
        if both:
            pl.notes.append(f"Reclaim bar {_tf(close_m)} after sweeps on both sides: ambiguous, skipped.")
            continue
        rc = day.index[j] + BAR
        if busy_until is not None and rc <= busy_until:
            pl.notes.append(f"Reclaim bar {_tf(close_m)} ignored: earlier order or position still working (5m estimate).")
            continue
        side = -1 if up else 1
        lv = levels(side, float(b.open), float(b.close), sweep_ext, atr, o)
        sig = Signal(side, rc, float(b.open), float(b.close), sweep_ext,
                     cancel_at=rc + pd.Timedelta(minutes=o["entry_cancel_min"]), **lv)
        pl.signals.append(sig)
        if sig.skip:                                           # not traded: keep watching for the next sweep
            sig.order_status = "skipped"
            continue
        after = day.iloc[j + 1:]
        sig.order_status, k = _order_status(sig, after)
        if sig.order_status == "pending":
            busy_until = sig.cancel_at
        elif sig.order_status == "expired":
            busy_until = sig.cancel_at - BAR
        elif sig.order_status == "cancelled_target":
            busy_until = after.index[k] + BAR
        else:                                                  # traded through: follow the trade
            ev, i = _walk(after.iloc[k:], side, sig.stop, sig.target)
            if ev == "open":
                busy_until = pd.Timestamp.max.tz_localize("UTC")
            else:
                busy_until = after.index[k + i] + BAR
                wins += ev == "target"
                losses += ev == "stop"
                sig.order_status = f"filled, exited {ev} at {after.index[k + i].tz_convert(ET) + BAR:%H:%M} (5m estimate)"
    if pl.signals:
        pl.status = "signal"
    elif dm[-1] + 5 >= last:
        pl.status = "no_signal_window_closed"
    return pl


def _usd(pts: float, qty: int) -> str:
    v = pts * PV * qty
    return f"{'+' if v >= 0 else '−'}${abs(v):,.0f}"


def alert_text(pl: Plan, p: dict) -> str:
    o = p["orb_atr"]; tf = lambda t: t.tz_convert(ET).strftime("%H:%M")
    L = [f"ORB fade v0.11 paper | {pl.date} | ATR{o['atr_sessions']} {pl.atr:.1f} pts | min sweep "
         f"{o['min_sweep_atr'] * pl.atr:.2f} pts | stop allowed {o['stop_min_atr'] * pl.atr:.2f}–{o['stop_max_atr'] * pl.atr:.2f} pts"]
    if pl.orh is not None:
        L.append(f"Range {o['range_start_et']}–{o['range_end_et']}: {pl.orl:.2f} – {pl.orh:.2f} ({pl.orh - pl.orl:.2f} pts) | "
                 f"arms above {pl.orh + o['min_sweep_atr'] * pl.atr:.2f} / below {pl.orl - o['min_sweep_atr'] * pl.atr:.2f}")
    msg = {"no_range_yet": f"Range not complete yet (needs the bars to {o['range_end_et']} closed).",
           "waiting": f"Waiting for a sweep ≥ {o['min_sweep_atr']:g} ATR beyond the range and a 5m close back inside "
                      f"(reclaim bars closing by {o['last_signal_close_et']}).",
           "no_signal_window_closed": "Setup window closed with no reclaim. NO TRADE TODAY."}.get(pl.status)
    if msg: L.append(msg)
    for k, s in enumerate(pl.signals):
        latest = k == len(pl.signals) - 1
        side = "LONG" if s.side > 0 else "SHORT"; edge = "low" if s.side > 0 else "high"
        if not latest:
            L.append(f"Earlier reclaim {side} at {tf(s.reclaim_close)} (limit {s.limit:.2f}, "
                     f"{'skipped: ' + s.skip if s.skip else s.order_status}). One order/position at a time; day limits apply.")
            continue
        L.append(f"SIGNAL: {side} — reclaim bar closed {tf(s.reclaim_close)} ET back inside after sweeping the range {edge} "
                 f"(open {s.bar_open:.2f}, close {s.bar_close:.2f}). Sweep extreme {s.sweep_ext:.2f}.")
        if s.skip:
            L.append(f"  SKIP: {s.skip}. NO TRADE on this setup (LMT would be {s.limit:.2f}, SL {s.stop:.2f}). "
                     f"Keep watching for a new sweep until {o['last_signal_close_et']}.")
        else:
            q = s.qty
            L += [f"  Order status (5m estimate): {s.order_status}.",
                  f"  LMT {s.limit:.2f}  ({o['entry_body_frac']:.0%} of body from close); cancel at {tf(s.cancel_at)} ET or if price reaches TP first",
                  f"  SL  {s.stop:.2f}  {s.stop_pts:.2f} pts, {_usd(-s.stop_pts, q)} (sweep extreme {s.sweep_ext:.2f} + {o['stop_buffer_atr']:g} ATR, rounded out)",
                  f"  TP  {s.target:.2f}  {s.target_pts:.2f} pts, {_usd(s.target_pts, q)} ({o['target_x_stop']:g} × stop)",
                  f"  $ for 1 MNQ: risk {_usd(-s.stop_pts, 1)}, reward {_usd(s.target_pts, 1)}",
                  f"  Size {q} MNQ (min({o['max_contracts']}, floor(${o['risk_usd']:.0f} / ${s.stop_pts * PV:.0f}))).",
                  f"  No breakeven move, no other exit. Flat by {o['flat_et']} ET. One win and done; stop after "
                  f"{o['max_losses_per_day']} losses or −${o['day_loss_lock_usd']} on the day. You place the order manually."]
    L += [f"Note: {n}" for n in pl.notes]
    return "\n".join(L)


def manage_advice(b5: pd.DataFrame, side: int, fill: float, entry_ts: pd.Timestamp, stop: float, o: dict,
                  target: float | None = None) -> str:
    """Advice from CLOSED 5m bars since entry (bar containing the entry counts; on it only the stop is checked).
    stop = the SL from the plan; target defaults to target_x_stop x |fill - stop| from the fill, rounded out."""
    if (stop - fill) * side >= 0:
        raise ValueError(f"stop {stop:.2f} is on the wrong side of the fill {fill:.2f}")
    tgt = target if target is not None else target_from(side, fill, stop, o)
    bars = b5[b5.index + BAR > entry_ts]
    ev, i = _walk(bars, side, stop, tgt)
    if ev == "target":
        t = (bars.index[i] + BAR).tz_convert(ET).strftime("%H:%M")
        return f"Target {tgt:.2f} traded through (bar closing {t}) — you should be out (TP). Log it and STOP for the day."
    if ev == "stop":
        t = (bars.index[i] + BAR).tz_convert(ET).strftime("%H:%M")
        return f"Stop {stop:.2f} was touched (bar closing {t}) — you should be out. Log it (SL)."
    sd = abs(fill - stop)
    return (f"Open. Keep SL {stop:.2f} ({_usd(-sd, 1)}/MNQ) and TP {tgt:.2f} ({_usd(abs(tgt - fill), 1)}/MNQ). "
            f"No breakeven move. Flat by {o['flat_et']} ET.")
