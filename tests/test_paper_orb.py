import datetime as dt
import numpy as np
import pandas as pd
import pytest

from brooks.config import load_params
from brooks.paper import orb

ET = "America/New_York"


def make_bars(days, today, today_closes, rng_hi=100.5, rng_lo=99.5):
    """15 prior sessions of flat-ish 5m bars (range ~100 pts) + today's 09:30.. bars."""
    rows = []
    for d in days:
        for k in range(78):
            t = pd.Timestamp(f"{d} 09:30", tz=ET) + pd.Timedelta(minutes=5 * k)
            base = 20000 + (k % 5)
            rows.append((t.tz_convert("UTC"), base, base + 50 if k == 10 else base + 1, base - 50 if k == 20 else base - 1, base))
    for k, (o, h, l, c) in enumerate(today_closes):
        t = pd.Timestamp(f"{today} 09:30", tz=ET) + pd.Timedelta(minutes=5 * k)
        rows.append((t.tz_convert("UTC"), o, h, l, c))
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).set_index("ts")
    return df


def sessions(n=16):
    ds = pd.bdate_range("2025-02-03", periods=n + 1)
    return [d.date() for d in ds[:-1]], ds[-1].date()


def test_signal_long_and_closed_bar_rule():
    p = load_params(); days, today = sessions()
    # range bars 09:30-09:45: high 20010 low 19995; then breakout bar closing above at 09:50-09:55 bar
    bars = [(20000, 20005, 19995, 20002), (20002, 20010, 19998, 20005), (20005, 20008, 19996, 20000),
            (20000, 20004, 19999, 20003), (20003, 20020, 20002, 20015)]
    b = make_bars(days, today, bars)
    pl = orb.plan_today(b, today, p, atr=250.0)
    assert pl.status == "signal" and pl.side == 1
    assert pl.signal_close.tz_convert(ET).strftime("%H:%M") == "09:55"
    assert pl.stop_pts == pytest.approx(20.0) and pl.target_pts == pytest.approx(40.0) and pl.qty == 3
    # truncating the last bar (still forming) must remove the signal
    pl2 = orb.plan_today(b.iloc[:-1], today, p, atr=250.0)
    assert pl2.status == "waiting"


def test_wide_range_skips_and_qty_scales():
    p = load_params(); days, today = sessions()
    bars = [(20000, 20080, 19990, 20070)] * 3
    pl = orb.plan_today(make_bars(days, today, bars), today, p, atr=250.0)
    assert pl.status == "skip_wide_range"
    pl = orb.plan_today(make_bars(days, today, [(20000, 20010, 19995, 20002)] * 3), today, p, atr=400.0)
    assert pl.qty == 1 and pl.stop_pts == pytest.approx(32.0)      # 0.08*400; $125/($64) -> 1


def test_atr_is_causal_and_needs_history():
    days, today = sessions()
    b = make_bars(days, today, [(20000, 20010, 19995, 20002)] * 3)
    a1 = orb.daily_atr(b, today)
    assert a1 is not None and a1 > 0
    b2 = make_bars(days[:5], today, [(20000, 20010, 19995, 20002)] * 3)
    assert orb.daily_atr(b2, today) is None
    # today's own bars must not change ATR
    b3 = make_bars(days, today, [(20000, 21000, 19000, 20002)] * 3)
    assert orb.daily_atr(b3, today) == pytest.approx(a1)


def test_manage_kill_and_be():
    b = make_bars(*[sessions()[0]], sessions()[1], [])
    today = sessions()[1]
    mk = lambda rows: make_bars(sessions()[0], today, rows)
    # long fill 20015: bar1 makes new high, then 3 bars no new high -> kill
    rows = [(20015, 20025, 20012, 20020)] + [(20020, 20024, 20015, 20018)] * 3
    bars = mk(rows); t0 = pd.Timestamp(f"{today} 09:30", tz=ET).tz_convert("UTC")
    msg = orb.manage_advice(bars, 1, 20015.0, t0, 20.0, 40.0, 20.0, 3)
    assert msg.startswith("KILL")
    rows = [(20015, 20040, 20012, 20038)] + [(20038, 20039, 20030, 20035)]
    assert "BE rule active" in orb.manage_advice(mk(rows), 1, 20015.0, t0, 20.0, 40.0, 20.0, 3)
