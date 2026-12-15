"""Paper-trading ORB fade advisor (rules v0.9, `orb_atr` in params.yaml, rulebook §3b). Deterministic.
A human places every order. Reference mechanics: strategies/playbook_shared/15_orb_fade_v09.py.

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
    side: int                         # +1 LONG (broke below, reclaimed), -1 SHORT (broke above, reclaimed)
    reclaim_close: pd.Timestamp       # close time of the reclaim bar (UTC)
    bar_open: float
    bar_close: float
    limit: float
    stop: float
    target: float
    be_trigger: float
    be_stop: float
    cancel_at: pd.Timestamp           # limit cancel time (UTC)
    order_status: str = "pending"     # pending | traded_through | cancelled_target | expired (5m-bar estimate)


@dataclass
class Plan:
    date: dt.date
    atr: float
    R: float                          # 1R in points
    stop_pts: float
    target_pts: float
    qty: int
    status: str = "no_range_yet"      # no_range_yet | waiting | signal | no_signal_window_closed
    orh: float | None = None
    orl: float | None = None
    signals: list[Signal] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def last(self) -> Signal | None:
        return self.signals[-1] if self.signals else None


def levels(side: int, bar_open: float, bar_close: float, R: float, o: dict) -> dict:
    """Limit / stop / target / BE prices for a reclaim bar (side = trade direction)."""
    ent = _q(bar_close - side * o["entry_body_frac"] * abs(bar_open - bar_close))
    return dict(limit=ent, stop=_q(ent - side * o["stop_r"] * R), target=_q(ent + side * o["target_r"] * R),
                be_trigger=_q(ent + side * o["breakeven_at_r"] * R), be_stop=_q(ent + side * o["breakeven_to_r"] * R))


def size(stop_pts: float, o: dict) -> int:
    return int(min(o["max_contracts"], np.floor(o["risk_usd"] / (stop_pts * PV)))) if stop_pts > 0 else 0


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


def _walk(bars: pd.DataFrame, side: int, fill: float, R: float, o: dict) -> tuple[str, int | None, float, bool]:
    """Walk closed 5m bars from the fill bar: on the fill bar only the stop counts; then stop, target, BE move
    (in that order, like the backtest). Returns (event 'stop'|'be'|'target'|'open', bar position, stop, be_moved)."""
    tgt = _q(fill + side * o["target_r"] * R)
    be_trig, be_stop = _q(fill + side * o["breakeven_at_r"] * R), _q(fill + side * o["breakeven_to_r"] * R)
    st, be = _q(fill - side * o["stop_r"] * R), False
    for i in range(len(bars)):
        b = bars.iloc[i]
        if (side > 0 and b.low <= st) or (side < 0 and b.high >= st):
            return ("be" if be else "stop"), i, st, be
        if i == 0: continue
        if (side > 0 and b.high >= tgt + TICK) or (side < 0 and b.low <= tgt - TICK):
            return "target", i, st, be
        if not be and ((side > 0 and b.high >= be_trig) or (side < 0 and b.low <= be_trig)):
            st, be = be_stop, True
    return "open", None, st, be


def plan_today(b5: pd.DataFrame, today: dt.date, p: dict, atr: float | None = None, fomc: bool = False) -> Plan:
    """b5 must hold CLOSED 5m bars only (load_bars does this)."""
    o = p["orb_atr"]
    atr = atr or daily_atr(b5, today, o["atr_sessions"])
    if atr is None:
        raise ValueError(f"Need {o['atr_sessions'] + 1}+ prior RTH sessions in the file, or pass --atr")
    R = o["r_atr"] * atr
    sd, td = o["stop_r"] * R, o["target_r"] * R
    pl = Plan(today, atr, R, sd, td, size(sd, o))
    if pl.qty < 1:
        pl.notes.append(f"size 0: stop ${sd * PV:.0f} > risk ${o['risk_usd']:.0f} (1 MNQ). No trade today.")
    if o.get("max_range_atr"):
        raise ValueError("max_range_atr is set in params but v0.9 has no range-width skip; update orb.py with the rule")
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
    armed = {1: False, -1: False}                              # 1 = traded above the range (-> short)
    busy_until = None                                          # earlier order/position blocks new ones
    wins = losses = 0
    for j in np.flatnonzero(dm >= re_):
        close_m = dm[j] + 5
        if close_m > last: break
        if wins >= 1 or losses >= o["max_losses_per_day"]: break
        b = day.iloc[j]
        if b.high > pl.orh: armed[1] = True
        if b.low < pl.orl: armed[-1] = True
        if not (pl.orl < b.close < pl.orh) or not (armed[1] or armed[-1]):
            continue
        both = armed[1] and armed[-1]
        armed = {1: False, -1: False}                          # a side re-arms only after a new cross
        if both:
            pl.notes.append(f"Reclaim bar {_tf(close_m)} after crosses on both sides: ambiguous, skipped.")
            continue
        rc = day.index[j] + BAR
        if busy_until is not None and rc <= busy_until:
            pl.notes.append(f"Reclaim bar {_tf(close_m)} ignored: earlier order or position still working (5m estimate).")
            continue
        side = -1 if _broke_above(day, j, pl.orh, pl.orl) else 1
        lv = levels(side, float(b.open), float(b.close), R, o)
        sig = Signal(side, rc, float(b.open), float(b.close), cancel_at=rc + pd.Timedelta(minutes=o["entry_cancel_min"]), **lv)
        after = day.iloc[j + 1:]
        sig.order_status, k = _order_status(sig, after)
        pl.signals.append(sig)
        if sig.order_status == "pending":
            busy_until = sig.cancel_at
        elif sig.order_status == "expired":
            busy_until = sig.cancel_at - BAR
        elif sig.order_status == "cancelled_target":
            busy_until = after.index[k] + BAR
        else:                                                  # traded through: follow the trade
            ev, i, _, _ = _walk(after.iloc[k:], side, sig.limit, R, o)
            if ev == "open":
                busy_until = pd.Timestamp.max.tz_localize("UTC")
            else:
                busy_until = after.index[k + i] + BAR
                wins += ev == "target" or (ev == "be" and o["breakeven_to_r"] > 0)
                losses += ev == "stop"
                sig.order_status = f"filled, exited {ev} at {after.index[k + i].tz_convert(ET) + BAR:%H:%M} (5m estimate)"
    if pl.signals:
        pl.status = "signal"
    elif dm[-1] + 5 >= last:
        pl.status = "no_signal_window_closed"
    return pl


def _broke_above(day: pd.DataFrame, j: int, orh: float, orl: float) -> bool:
    """Which edge was crossed most recently (only one side is armed when this is called)."""
    for k in range(j, -1, -1):
        b = day.iloc[k]
        if b.high > orh: return True
        if b.low < orl: return False
    raise AssertionError("reclaim without a cross")


def _usd(pts: float, qty: int) -> str:
    v = pts * PV * qty
    return f"{'+' if v >= 0 else '−'}${abs(v):,.0f}"


def _r(x: float) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x):g}R"


def alert_text(pl: Plan, p: dict) -> str:
    o = p["orb_atr"]; tf = lambda t: t.tz_convert(ET).strftime("%H:%M")
    L = [f"ORB fade v0.9 paper | {pl.date} | ATR{o['atr_sessions']} {pl.atr:.1f} pts | 1R = {pl.R:.2f} pts "
         f"(stop {pl.stop_pts:.2f}, target {pl.target_pts:.2f}) | size {pl.qty} MNQ"]
    if pl.orh is not None:
        L.append(f"Range {o['range_start_et']}–{o['range_end_et']}: {pl.orl:.2f} – {pl.orh:.2f} ({pl.orh - pl.orl:.2f} pts)")
    msg = {"no_range_yet": f"Range not complete yet (needs the bars to {o['range_end_et']} closed).",
           "waiting": f"Waiting for a bar beyond the range and a 5m close back inside (reclaim bars closing by {o['last_signal_close_et']}).",
           "no_signal_window_closed": "Setup window closed with no reclaim. NO TRADE TODAY."}.get(pl.status)
    if msg: L.append(msg)
    for k, s in enumerate(pl.signals):
        latest = k == len(pl.signals) - 1
        side = "LONG" if s.side > 0 else "SHORT"; edge = "low" if s.side > 0 else "high"
        if not latest:
            L.append(f"Earlier reclaim {side} at {tf(s.reclaim_close)} (limit {s.limit:.2f}, {s.order_status}). "
                     f"One order/position at a time: ignore the newer one if that trade is still open; day limits apply.")
            continue
        q = pl.qty
        L += [f"SIGNAL: {side} — reclaim bar closed {tf(s.reclaim_close)} ET back inside after trading beyond the range {edge} "
              f"(open {s.bar_open:.2f}, close {s.bar_close:.2f}). Order status (5m estimate): {s.order_status}.",
              f"  LMT {s.limit:.2f}  ({o['entry_body_frac']:.0%} of body from close); cancel at {tf(s.cancel_at)} ET or if price reaches TP first",
              f"  SL  {s.stop:.2f}  {_usd(-abs(s.stop - s.limit), q)} ({_r(-o['stop_r'])})",
              f"  TP  {s.target:.2f}  {_usd(abs(s.target - s.limit), q)} ({_r(o['target_r'])})",
              f"  BE  at {s.be_trigger:.2f} ({_r(o['breakeven_at_r'])}) → move SL to {s.be_stop:.2f} ({_r(o['breakeven_to_r'])}, "
              f"{_usd(abs(s.be_stop - s.limit), q)})",
              (f"  Contracts {q} MNQ (min({o['max_contracts']}, floor(${o['risk_usd']:.0f} / ${pl.stop_pts * PV:.0f}))). "
               if q >= 1 else f"  size 0: stop ${pl.stop_pts * PV:.0f} > risk ${o['risk_usd']:.0f}. NO TRADE. "),
              f"  No other exit. Flat by {o['flat_et']} ET. One win and done; stop after {o['max_losses_per_day']} losses "
              f"or −${o['day_loss_lock_usd']} on the day. You place the order manually."]
    L += [f"Note: {n}" for n in pl.notes]
    return "\n".join(L)


def manage_advice(b5: pd.DataFrame, side: int, fill: float, entry_ts: pd.Timestamp, R: float, o: dict) -> str:
    """Advice from CLOSED 5m bars since entry (bar containing the entry counts; on it only the stop is checked)."""
    bars = b5[b5.index + BAR > entry_ts]
    tgt = _q(fill + side * o["target_r"] * R)
    be_trig, be_stop = _q(fill + side * o["breakeven_at_r"] * R), _q(fill + side * o["breakeven_to_r"] * R)
    ev, i, st, be = _walk(bars, side, fill, R, o)
    if ev != "open":
        t = (bars.index[i] + BAR).tz_convert(ET).strftime("%H:%M")
        if ev == "target":
            return f"Target {tgt:.2f} traded through (bar closing {t}) — you should be out (TP). Log it and STOP for the day."
        return f"{'BE stop' if be else 'Stop'} {st:.2f} was touched (bar closing {t}) — you should be out. Log it ({'BE' if be else 'SL'})."
    out = [f"BE rule active: move SL to {be_stop:.2f} ({_r(o['breakeven_to_r'])})." if be
           else f"BE not reached yet (needs {be_trig:.2f}, {_r(o['breakeven_at_r'])}; then SL → {be_stop:.2f})."]
    out.append(f"SL {st:.2f} | TP {tgt:.2f} | 1R {R:.2f} pts | flat by {o['flat_et']} ET")
    return "\n".join(out)
