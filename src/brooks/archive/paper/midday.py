"""Paper-trading midday box breakout (EXPERIMENTAL, rules v0.12, `midday_box` in params.yaml, rulebook §3c).
It FAILED validation: paper only, not an edge. Deterministic; a human places every order.
Reference mechanics: strategies/playbook_shared/17_midday_consolidation.py `run` with BASE + w=0.20, loc="none",
stop="box", tgt="k", k=1.5, sig_end=900.

Input: the same bar CSV as the ORB advisor (1m or 5m). `orb.load_bars` drops forming bars and builds closed 5m bars;
the 5m bars 11:00-11:55 give the same box high/low as the 1m bars 11:00-11:59.
Every threshold comes from params["midday_box"]; ATR = the ORB advisor's ATR (params["orb_atr"]["atr_sessions"]).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from brooks.archive.paper.orb import BAR, ET, PV, TICK, _hm, _out, _tf, daily_atr, load_bars  # noqa: F401  (load_bars re-exported)

STATUSES = ("waiting_box", "box_too_wide", "waiting_trigger", "signal", "skip", "window_closed")


@dataclass
class MiddayPlan:
    date: dt.date
    atr: float
    status: str = "waiting_box"
    fomc: bool = False
    cutoff_et: str = ""                           # last trigger close allowed today (15:00; FOMC 13:30)
    box_high: float | None = None
    box_low: float | None = None
    side: int = 0                                 # +1 LONG (close above box), -1 SHORT (close below box)
    trigger_close: pd.Timestamp | None = None     # close time of the trigger bar (UTC)
    trigger_price: float | None = None            # trigger bar close
    entry: float | None = None                    # next bar open, if that bar has closed; else None
    entry_ref: str = ""
    stop: float | None = None
    target: float | None = None
    stop_pts: float | None = None
    target_pts: float | None = None
    risk_usd: float | None = None                 # $ risk for 1 MNQ
    qty: int = 0
    skip: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def box_pts(self) -> float | None:
        return None if self.box_high is None else self.box_high - self.box_low

    @property
    def box_atr(self) -> float | None:
        return None if self.box_high is None else self.box_pts / self.atr


def _check(o: dict) -> None:
    if (o.get("entry") != "market_next_bar" or o.get("trades_per_day") != 1 or o.get("max_contracts") != 1
            or (_hm(o["box_end_et"]) - _hm(o["box_start_et"])) % 5):
        raise ValueError("params midday_box differ from what midday.py implements (v0.12); update midday.py with the rule")


def levels(side: int, entry: float, box_high: float, box_low: float, o: dict) -> dict:
    """Stop n ticks beyond the far side of the box (rounded out), target = target_x_stop x stop distance (rounded out)."""
    n = o["stop_ticks_beyond_box"] * TICK
    stop = float(np.floor(round(box_low / TICK, 9)) * TICK - n) if side > 0 else float(np.ceil(round(box_high / TICK, 9)) * TICK + n)
    sd = (entry - stop) * side
    if sd <= 0:
        return dict(stop=stop, target=None, stop_pts=sd, target_pts=None, risk_usd=None, qty=0,
                    skip=f"entry {entry:.2f} is already beyond the stop {stop:.2f}")
    tp = _out(o["target_x_stop"] * sd)
    risk = sd * PV
    qty, skip = 1, None
    if risk > o["risk_usd"]:
        qty, skip = 0, f"size 0: stop ${risk:.0f} > risk ${o['risk_usd']:.0f}"
    return dict(stop=stop, target=entry + side * tp, stop_pts=sd, target_pts=tp, risk_usd=risk,
                qty=min(qty, o["max_contracts"]), skip=skip)


def plan_midday(bars: pd.DataFrame, today: dt.date, params: dict, atr: float | None = None, fomc: bool = False) -> MiddayPlan:
    """bars must hold CLOSED 5m bars only (orb.load_bars does this)."""
    o = params["midday_box"]; _check(o)
    atr = atr or daily_atr(bars, today, params["orb_atr"]["atr_sessions"])
    if atr is None:
        raise ValueError(f"Need {params['orb_atr']['atr_sessions'] + 1}+ prior RTH sessions in the file, or pass --atr")
    pl = MiddayPlan(today, atr, fomc=fomc)
    bs, be = _hm(o["box_start_et"]), _hm(o["box_end_et"])
    ts = _hm(o["trigger_start_et"])
    last = _hm(o["last_trigger_close_et"])
    if fomc:
        last = min(last, _hm(o["fomc_no_entry_after_et"]))
        pl.notes.append(f"FOMC day: no entry after {o['fomc_no_entry_after_et']}, flat by {o['fomc_flat_et']}.")
    pl.cutoff_et = _tf(last)
    et = bars.index.tz_convert(ET); m = et.hour * 60 + et.minute
    day = bars[(et.date == today) & (m >= bs) & (m < 960)]
    dm = np.array([x.hour * 60 + x.minute for x in day.index.tz_convert(ET)], dtype=int)
    if not dm.size or dm.max() < be - 5:                      # 11:55 bar (= 1m bars to 11:59) not closed yet
        return pl
    box = day[dm < be]
    pl.box_high, pl.box_low = float(box.high.max()), float(box.low.min())
    if pl.box_pts > o["max_box_atr"] * atr + 1e-9:
        pl.status = "box_too_wide"
        return pl
    pl.status = "waiting_trigger"
    for j in np.flatnonzero(dm >= ts):
        close_m = dm[j] + 5
        b = day.iloc[j]
        side = 1 if b.close > pl.box_high else -1 if b.close < pl.box_low else 0
        if close_m > last:                                    # no close outside by the cutoff
            pl.status = "window_closed"
            if side:
                pl.notes.append(f"First close outside the box at {_tf(close_m)} is after the {_tf(last)} cutoff: no trade.")
            return pl
        if not side:
            continue
        pl.side, pl.trigger_close, pl.trigger_price = side, day.index[j] + BAR, float(b.close)
        nxt = day[day.index == pl.trigger_close]
        if len(nxt):
            pl.entry = float(nxt.open.iloc[0])
            pl.entry_ref = f"next bar open {pl.entry:.2f}"
            est = pl.entry
        else:
            pl.entry_ref = "market at next open (levels below estimated from the trigger close; recompute at your fill)"
            est = pl.trigger_price
        lv = levels(side, est, pl.box_high, pl.box_low, o)
        for k, v in lv.items():
            setattr(pl, k, v)
        pl.status = "skip" if pl.skip else "signal"
        return pl                                             # first close outside decides the day
    if dm.size and dm[-1] + 5 >= last:
        pl.status = "window_closed"
    return pl


def _usd(v: float) -> str:
    return f"{'+' if v >= 0 else '−'}${abs(v):,.0f}"


def alert_text(pl: MiddayPlan, p: dict) -> str:
    o = p["midday_box"]
    L = [f"Midday box v0.12 EXPERIMENTAL (failed validation, paper only) | {pl.date} | ATR{p['orb_atr']['atr_sessions']} "
         f"{pl.atr:.1f} pts | max box {o['max_box_atr']:g} ATR = {o['max_box_atr'] * pl.atr:.2f} pts"]
    if pl.box_high is not None:
        L.append(f"Box {o['box_start_et']}–{o['box_end_et']}: {pl.box_low:.2f} – {pl.box_high:.2f} "
                 f"({pl.box_pts:.2f} pts, {pl.box_atr:.3f} ATR)")
    msg = {"waiting_box": f"Box not complete yet (needs the bars to {o['box_end_et']} closed).",
           "box_too_wide": f"Box wider than {o['max_box_atr']:g} ATR. NO MIDDAY TRADE TODAY.",
           "waiting_trigger": f"Waiting for a 5m close above {pl.box_high:.2f} (LONG) or below {pl.box_low:.2f} (SHORT), "
                              f"closing by {pl.cutoff_et} ET.",
           "window_closed": "Window closed with no trade. NO MIDDAY TRADE TODAY."}.get(pl.status)
    if msg: L.append(msg)
    if pl.status in ("signal", "skip"):
        side = "LONG" if pl.side > 0 else "SHORT"
        L.append(f"{'SIGNAL' if pl.status == 'signal' else 'SKIP'}: {side} — 5m bar closed "
                 f"{pl.trigger_close.tz_convert(ET):%H:%M} ET at {pl.trigger_price:.2f}, "
                 f"{'above the box high' if pl.side > 0 else 'below the box low'}. First close outside decides the day.")
        L.append(f"  Entry: {pl.entry_ref}")
        L.append(f"  SL  {pl.stop:.2f}  ({o['stop_ticks_beyond_box']} tick beyond the box {'low' if pl.side > 0 else 'high'})"
                 + (f", {pl.stop_pts:.2f} pts, {_usd(-pl.risk_usd)} for 1 MNQ" if pl.risk_usd is not None else ""))
        if pl.target is not None:
            L.append(f"  TP  {pl.target:.2f}  {pl.target_pts:.2f} pts, {_usd(pl.target_pts * PV)} for 1 MNQ ({o['target_x_stop']:g} × stop)")
        if pl.skip:
            L.append(f"  {pl.skip}. NO TRADE (size 0). Done for the day.")
        else:
            L.append(f"  Size {pl.qty} MNQ (skip if 1 MNQ at the stop > ${o['risk_usd']:.0f}).")
            L.append(f"  Only if flat (no ORB order/position) and the day is above −${p['orb_atr']['day_loss_lock_usd']}. "
                     f"Bracket SL/TP, no other exit; flat by {o['fomc_flat_et'] if pl.fomc else o['flat_et']} ET. You place the order manually.")
    L += [f"Note: {n}" for n in pl.notes]
    L.append("Check news yourself (no positions or orders T−2..T+2 min around FOMC/CPI/NFP).")
    return "\n".join(L)
