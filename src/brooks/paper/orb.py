"""Paper-trading ORB advisor (rules v0.6, `orb_atr` in params.yaml). Deterministic. A human places every order.

Input: OHLC bars CSV (1-min or 5-min; TradingView/Tradovate export). Time column: unix seconds (UTC), ISO with
offset, or naive (treated as America/New_York). Bars still forming at `now` are dropped (closed bars only).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

ET = "America/New_York"
TICK, PV, COMM = 0.25, 2.0, 1.20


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
    if step < pd.Timedelta(minutes=5):
        df = df.resample("5min", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    now = now or pd.Timestamp.now(tz="UTC")
    return df[df.index + pd.Timedelta(minutes=5) <= now]            # closed bars only


def _hm(s: str) -> int:
    h, m = s.split(":"); return int(h) * 60 + int(m)


def daily_atr(b5: pd.DataFrame, today: dt.date, n: int = 14) -> float | None:
    et = b5.index.tz_convert(ET); m = et.hour * 60 + et.minute
    sel = (m >= 570) & (m < 960) & (et.date < today)
    g = b5[sel].groupby(et[sel].date).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    g = g[g.index < today]
    if len(g) < n + 1: return None
    pc = g.c.shift()
    tr = np.maximum(g.h - g.l, np.maximum((g.h - pc).abs(), (g.l - pc).abs()))
    return float(tr.iloc[-n:].mean())


def is_ism_day(d: dt.date) -> bool:
    bd = pd.bdate_range(d.replace(day=1), d + dt.timedelta(days=1))
    bd = [x.date() for x in bd]
    return len(bd) >= 3 and d in (bd[0], bd[2])


def _q(x: float) -> float:
    return round(x / TICK) * TICK


@dataclass
class Plan:
    date: dt.date
    atr: float
    status: str                       # no_range_yet | skip_wide_range | waiting | signal | no_signal_window_closed
    orh: float | None = None
    orl: float | None = None
    side: int | None = None
    signal_close: pd.Timestamp | None = None
    stop_pts: float = 0.0
    target_pts: float = 0.0
    be_pts: float = 0.0
    qty: int = 0
    notes: list[str] = field(default_factory=list)


def plan_today(b5: pd.DataFrame, today: dt.date, p: dict, atr: float | None = None, fomc: bool = False) -> Plan:
    o = p["orb_atr"]
    atr = atr or daily_atr(b5, today, o["atr_sessions"])
    if atr is None:
        raise ValueError("Need 15+ prior RTH sessions in the file, or pass --atr")
    S, T, BE = (_q(o[k] * atr) for k in ("stop_atr", "target_atr", "breakeven_at_atr"))
    qty = int(min(o["max_contracts"], np.floor(o["risk_usd"] / (S * PV)))) if S > 0 else 0
    pl = Plan(today, atr, "no_range_yet", stop_pts=S, target_pts=T, be_pts=BE, qty=qty)
    et = b5.index.tz_convert(ET); m = et.hour * 60 + et.minute
    day = b5[(et.date == today) & (m >= 570) & (m < 960)]
    dm = np.array([x.hour * 60 + x.minute for x in day.index.tz_convert(ET)])
    r = day[(dm >= _hm(o["range_start_et"])) & (dm < _hm(o["range_end_et"]))]
    if len(r) < 3: return pl
    pl.orh, pl.orl = float(r.high.max()), float(r.low.min())
    if pl.orh - pl.orl > o["max_range_atr"] * atr:
        pl.status = "skip_wide_range"
        pl.notes.append(f"Opening range {pl.orh - pl.orl:.2f} pts > {o['max_range_atr'] * atr:.2f} pts allowed. No trade today.")
        return pl
    if qty < 1:
        pl.status = "skip_wide_range"; pl.notes.append(f"Stop {S:.2f} pts: 1 contract exceeds ${o['risk_usd']} risk. No trade."); return pl
    pl.status = "waiting"
    if is_ism_day(today): pl.notes.append("ISM-type release day: signals closing 10:00/10:05 are skipped; check the calendar for other 10:00 releases.")
    if fomc: pl.notes.append(f"FOMC day: no entries after 13:30, flat by {o['fomc_flat_et']}.")
    c = day.close.to_numpy(); close_m = dm + 5
    ism_skip = [_hm(x) for x in o["no_entry_signal_closes_et"]] if is_ism_day(today) else []
    cands = []
    for side in (1, -1):
        L = pl.orh if side > 0 else -pl.orl
        for i in range(1, len(c)):
            cc, pc = (c[i], c[i - 1]) if side > 0 else (-c[i], -c[i - 1])
            if not (_hm(o["first_signal_close_et"]) <= close_m[i] <= _hm(o["last_signal_close_et"])): continue
            if cc > L and pc <= L:                       # first fresh cross per side
                if close_m[i] in ism_skip:
                    pl.notes.append(f"{'LONG' if side > 0 else 'SHORT'} signal at {close_m[i] // 60}:{close_m[i] % 60:02d} skipped (ISM window).")
                else:
                    cands.append((day.index[i] + pd.Timedelta(minutes=5), side))
                break
    if cands:
        pl.signal_close, pl.side = min(cands, key=lambda x: x[0]); pl.status = "signal"
    if pl.status == "waiting" and dm.size and dm[-1] + 5 > _hm(o["last_signal_close_et"]):
        pl.status = "no_signal_window_closed"; pl.notes.append("Signal window (to 11:00) closed with no breakout. No trade.")
    return pl


def alert_text(pl: Plan, p: dict) -> str:
    o = p["orb_atr"]; tf = lambda t: t.tz_convert(ET).strftime("%H:%M")
    head = f"ORB paper | {pl.date} | ATR14 {pl.atr:.1f} pts | stop {pl.stop_pts:.2f} / target {pl.target_pts:.2f} / BE at +{pl.be_pts:.2f} | size {pl.qty} MNQ"
    L = [head]
    if pl.orh is not None: L.append(f"Opening range {pl.orl:.2f} – {pl.orh:.2f} ({pl.orh - pl.orl:.2f} pts, limit {o['max_range_atr'] * pl.atr:.2f})")
    msg = {"no_range_yet": "Range not complete yet (needs the 09:30, 09:35, 09:40 bars closed).",
           "skip_wide_range": "SKIP TODAY.", "waiting": "Waiting for a 5m close beyond the range (09:50–11:00).",
           "no_signal_window_closed": "NO TRADE TODAY."}.get(pl.status)
    if msg: L.append(msg)
    if pl.status == "signal":
        side = "LONG" if pl.side > 0 else "SHORT"; sg = pl.side
        L += [f"SIGNAL: {side} — breakout bar closed at {tf(pl.signal_close)} ET. Enter MARKET now ({pl.qty} MNQ), reference = next bar open.",
              f"  Stop  = fill {'-' if sg > 0 else '+'} {pl.stop_pts:.2f} pts   Target = fill {'+' if sg > 0 else '-'} {pl.target_pts:.2f} pts",
              f"  At +{pl.be_pts:.2f} pts in your favour: move stop to entry {'+' if sg > 0 else '-'} 1 tick.",
              f"  Kill switch: after entry, if {o['kill_stale_bars']} consecutive 5m bars make no new {'high' if sg > 0 else 'low'}, exit at market at that bar's close.",
              f"  Flat by 15:50 ET. One win and done; stop after {o['max_losses_per_day']} losses or −${o['day_loss_lock_usd']} on the day.",
              f"  $ risk ≈ {pl.qty * (pl.stop_pts + 0.5) * PV:.0f} (+ slippage). You place the order manually."]
    L += [f"Note: {n}" for n in pl.notes]
    return "\n".join(L)


def manage_advice(b5: pd.DataFrame, side: int, fill: float, entry_ts: pd.Timestamp, pl_stop: float, pl_tgt: float,
                  pl_be: float, kill_bars: int = 3) -> str:
    """Advice from CLOSED 5m bars since entry (bar containing the entry counts)."""
    bars = b5[b5.index + pd.Timedelta(minutes=5) > entry_ts]
    H = bars.high.to_numpy() * side if side > 0 else -bars.low.to_numpy()
    L = bars.low.to_numpy() if side > 0 else -bars.high.to_numpy()
    C = bars.close.to_numpy() * side
    F = fill * side
    out, best, stale, be = [], F, 0, False
    for i in range(len(bars)):
        if L[i] <= F - pl_stop: return "Stop level was touched — you should be out (stop). Log it."
        if H[i] > F + pl_tgt: return "Target level was traded through — you should be out (target). Log it and STOP for the day."
        if H[i] >= F + pl_be: be = True
        if i > 0 or True:
            stale = 0 if H[i] > best else stale + 1
            best = max(best, H[i])
            if stale >= kill_bars and i >= 0:
                t = bars.index[i].tz_convert(ET).strftime("%H:%M")
                return f"KILL SWITCH: {kill_bars} bars without a new extreme (closed {t}+5m). Exit at market now."
    if be: out.append(f"BE rule active: stop must be at entry {'+' if side > 0 else '-'} 1 tick ({fill + side * TICK:.2f}).")
    else: out.append(f"BE not reached yet (needs {fill + side * pl_be:.2f}).")
    out.append(f"Stop {fill - side * pl_stop:.2f} | Target {fill + side * pl_tgt:.2f} | stale bars {stale}/{kill_bars}")
    return "\n".join(out)
