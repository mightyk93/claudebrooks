"""Paper ORB fade advisor, rules v0.11 (rulebook §3b)."""
import pandas as pd
import pytest

from brooks.archive.paper import load_archive_params as load_params
from brooks.archive.paper import orb

ET = "America/New_York"
RANGE = [(20000, 20010, 19990, 20002)] + [(20002, 20005, 19995, 20000)] * 5      # 09:30-09:55: H 20010 L 19990
FILL = (20000, 20004, 19996, 20001)                                             # inside, no sweep
# ATR 100 in most tests: min sweep 6 pts, stop buffer 2 pts, stop allowed 5..30 pts, target 1.5 x stop
SHORT = [(20008, 20017, 20006, 20012),       # 10:00 sweeps 7 pts above (>= 6), closes outside -> arms short
         (20012, 20013, 20003, 20004)]       # 10:05 closes inside -> reclaim; extreme 20017
LONG = (19992, 19996, 19982, 19995)          # sweeps 8 pts below and closes inside (same bar); extreme 19982


def make_bars(days, today, today_bars):
    """Prior sessions of flat-ish 5m bars + today's bars from 09:30."""
    rows = []
    for d in days:
        for k in range(78):
            t = pd.Timestamp(f"{d} 09:30", tz=ET) + pd.Timedelta(minutes=5 * k)
            base = 20000 + (k % 5)
            rows.append((t.tz_convert("UTC"), base, base + 50 if k == 10 else base + 1, base - 50 if k == 20 else base - 1, base))
    for k, (o, h, l, c) in enumerate(today_bars):
        t = pd.Timestamp(f"{today} 09:30", tz=ET) + pd.Timedelta(minutes=5 * k)
        rows.append((t.tz_convert("UTC"), o, h, l, c))
    return pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).set_index("ts").astype(float)


def sessions(n=16):
    ds = pd.bdate_range("2025-02-03", periods=n + 1)
    return [d.date() for d in ds[:-1]], ds[-1].date()


@pytest.fixture
def p():
    return load_params()


def plan(p, today_bars, atr=100.0):
    days, today = sessions()
    return orb.plan_today(make_bars(days, today, today_bars), today, p, atr=atr)


def test_params_are_v011(p):
    o = p["orb_atr"]
    assert o["max_range_atr"] is None and o.get("kill_stale_bars") is None
    assert o["breakeven_at_r"] is None and o["breakeven_to_r"] is None
    assert not {"r_atr", "stop_r", "target_r"} & set(o)
    assert (o["min_sweep_atr"], o["stop_buffer_atr"], o["stop_min_atr"], o["stop_max_atr"], o["target_x_stop"],
            o["max_contracts"], o["stop_mode"]) == (0.06, 0.02, 0.05, 0.30, 1.5, 1, "sweep_extreme")


def test_range_needs_last_range_bar(p):
    assert plan(p, RANGE[:-1]).status == "no_range_yet"
    pl = plan(p, RANGE)
    assert pl.status == "waiting" and (pl.orh, pl.orl) == (20010, 19990)


def test_min_sweep_arms(p):
    shallow = RANGE + [(20008, 20015.75, 20006, 20012), (20012, 20013, 20003, 20004)]   # 5.75 pts < 6: not armed
    assert plan(p, shallow).status == "waiting"
    exact = RANGE + [(20008, 20016, 20006, 20012), (20012, 20013, 20003, 20004)]        # exactly 0.06 ATR arms
    assert plan(p, exact).last.side == -1
    low = RANGE + [(19992, 19996, 19984.25, 19995)]                                      # 5.75 below: not armed
    assert plan(p, low).status == "waiting"
    assert plan(p, RANGE + [(19992, 19996, 19984, 19995)]).last.side == 1


def test_reclaim_short_levels(p):
    pl = plan(p, RANGE + SHORT, atr=100.0)
    assert pl.status == "signal" and len(pl.signals) == 1
    s = pl.last
    assert s.side == -1 and s.reclaim_close.tz_convert(ET).strftime("%H:%M") == "10:10" and s.skip is None
    assert s.sweep_ext == 20017
    assert s.limit == pytest.approx(20009.25)             # 20004 + 0.65*8 = 20009.2 -> tick
    assert s.stop_pts == pytest.approx(9.75) and s.stop == pytest.approx(20019.0)      # 20017 + 2 - 20009.25
    assert s.target_pts == pytest.approx(14.75) and s.target == pytest.approx(19994.5)  # 1.5*9.75 = 14.625 -> out
    assert s.cancel_at - s.reclaim_close == pd.Timedelta(minutes=15)
    assert s.qty == 1                                     # floor(175/19.5) = 8 -> capped at 1
    txt = orb.alert_text(pl, p)
    assert "SHORT" in txt and "LMT 20009.25" in txt and "SL  20019.00  9.75 pts, −$20" in txt
    assert "TP  19994.50  14.75 pts, +$30" in txt and "Sweep extreme 20017.00" in txt and "Size 1 MNQ" in txt
    assert "BE" not in txt and "R)" not in txt


def test_sweep_extreme_tracks_from_arming_through_reclaim(p):
    bars = RANGE + [(20008, 20017, 20006, 20014),        # arms, extreme 20017
                    (20014, 20021, 20012, 20018),        # still outside, new high 20021
                    (20018, 20019, 20003, 20004)]        # reclaim
    s = plan(p, bars).last
    assert s.sweep_ext == 20021 and s.stop == pytest.approx(20023.0)   # 20021 + 2 buffer
    s = plan(p, RANGE + [LONG]).last                      # same-bar reclaim long: its own low is the extreme
    assert s.side == 1 and s.sweep_ext == 19982 and s.limit == pytest.approx(19993.0)   # 19995 - 0.65*3 -> tick
    assert s.stop == pytest.approx(19980.0) and s.stop_pts == pytest.approx(13.0)
    assert s.target == pytest.approx(20012.5)             # 1.5 x 13 = 19.5


def test_stop_buffer_rounded_out_to_tick(p):
    s = plan(p, RANGE + SHORT, atr=103.0).last            # buffer 2.06 -> 20009.25 to 20019.06 = 9.81 -> 10.00
    assert s.stop_pts == pytest.approx(10.0) and s.stop == pytest.approx(20019.25)
    assert s.target == pytest.approx(19994.25)            # 1.5 x 10 = 15
    s = plan(p, RANGE + [LONG], atr=103.0).last           # 19993 - 19982 + 2.06 = 13.06 -> 13.25
    assert s.stop == pytest.approx(19979.75) and s.target == pytest.approx(20013.0)   # 19.875 -> 20.0


def test_stop_too_close_skipped_then_next_setup_traded(p):
    close = (20016, 20016.25, 20008, 20009)               # sweep 6.25, closes inside; LMT 20013.5, stop 4.75 < 5
    pl = plan(p, RANGE + [close, FILL] + SHORT)
    assert len(pl.signals) == 2
    first, s = pl.signals
    assert first.skip and "< 0.05 ATR" in first.skip and first.order_status == "skipped"
    assert s.skip is None and s.sweep_ext == 20017 and s.stop == pytest.approx(20019.0)   # extreme reset after reclaim
    pl = plan(p, RANGE + [close])
    txt = orb.alert_text(pl, p)
    assert pl.status == "signal" and "SKIP: stop 4.75 pts < 0.05 ATR" in txt and "NO TRADE on this setup" in txt


def test_stop_too_wide_skipped(p):
    bars = RANGE + [(20008, 20060, 20006, 20040), (20040, 20041, 20003, 20004)]   # LMT 20027.5, stop 34.5 > 30
    s = plan(p, bars).last
    assert s.skip and "> 0.3 ATR" in s.skip and s.stop_pts == pytest.approx(34.5)
    bars = RANGE + [(20008, 20055, 20006, 20040), (20040, 20041, 20003, 20004)]   # stop 29.5: allowed
    assert plan(p, bars).last.skip is None


def test_size_zero_above_risk(p):
    bars = RANGE + [(20008, 20150, 20006, 20090), (20090, 20091, 20003, 20004)]   # ATR 400: LMT 20060, stop 98 pts
    pl = plan(p, bars, atr=400.0)
    s = pl.last
    assert s.stop_pts == pytest.approx(98.0) and s.qty == 0 and s.skip == "size 0: stop $196 > risk $175"
    assert pl.status == "signal" and "size 0: stop $196 > risk $175" in orb.alert_text(pl, p)
    bars = RANGE + [(20008, 20100, 20006, 20090), (20090, 20091, 20003, 20004)]   # stop 48 pts = $96 -> 1 MNQ
    s = plan(p, bars, atr=400.0).last
    assert s.qty == 1 and s.skip is None


def test_no_signal_while_still_outside_and_range_bars_ignored(p):
    bars = [(20000, 20010, 19990, 20002), (20002, 20020, 19995, 20000)] + RANGE[2:]   # sweep inside range window
    assert plan(p, bars).status == "waiting"
    bars = RANGE + [SHORT[0], (20012, 20016, 20011, 20014)]                         # stays outside
    assert plan(p, bars).status == "waiting"


def test_no_signal_after_last_close(p):
    n_fill = (12 * 60 + 55 - (10 * 60 + 0)) // 5           # filler bars 10:00 .. 12:50 (last closes 12:55)
    base = RANGE + [FILL] * n_fill
    ok = plan(p, base + [LONG])                            # bar 12:55, closes 13:00 -> allowed
    assert ok.status == "signal" and ok.last.reclaim_close.tz_convert(ET).strftime("%H:%M") == "13:00"
    late = plan(p, base + [FILL, LONG])                    # bar 13:00, closes 13:05 -> too late
    assert late.status == "no_signal_window_closed" and not late.signals


def test_forming_bar_ignored(p, tmp_path):
    days, today = sessions()
    b = make_bars(days, today, RANGE + [LONG])
    assert orb.plan_today(b.iloc[:-1], today, p, atr=100.0).status == "waiting"
    f = tmp_path / "bars.csv"
    b.reset_index().assign(ts=lambda d: d.ts.map(lambda x: int(x.timestamp()))).to_csv(f, index=False)
    now = pd.Timestamp(f"{today} 10:03", tz=ET).tz_convert("UTC")            # 10:00 bar still forming
    lb = orb.load_bars(str(f), now)
    assert lb.index[-1].tz_convert(ET).strftime("%H:%M") == "09:55"
    assert orb.plan_today(lb, today, p, atr=100.0).status == "waiting"
    lb = orb.load_bars(str(f), now + pd.Timedelta(minutes=2))
    assert orb.plan_today(lb, today, p, atr=100.0).status == "signal"


def test_forming_bar_does_not_move_sweep_extreme(p):
    days, today = sessions()
    b = make_bars(days, today, RANGE + [LONG, (19995, 19996, 19950, 19960)])  # next bar dives (would be the extreme)
    s = orb.plan_today(b.iloc[:-1], today, p, atr=100.0).last
    assert s.sweep_ext == 19982 and s.stop == pytest.approx(19980.0)


def test_order_status_target_first(p):
    bars = RANGE + [LONG, (19995, 20013, 19994, 20010)]    # reaches TP 20012.5 first
    assert plan(p, bars).last.order_status == "cancelled_target"
    bars = RANGE + [LONG, (19995, 19998, 19990, 19996)]    # trades 19992.75 or lower
    assert plan(p, bars).last.order_status == "traded_through"


def test_atr_is_causal_and_needs_history():
    days, today = sessions()
    b = make_bars(days, today, RANGE)
    a1 = orb.daily_atr(b, today, 14)
    assert a1 is not None and a1 > 0
    assert orb.daily_atr(make_bars(days[:5], today, RANGE), today, 14) is None
    b3 = make_bars(days, today, [(20000, 21000, 19000, 20002)] * 3)
    assert orb.daily_atr(b3, today, 14) == pytest.approx(a1)


def test_manage_no_breakeven(p):
    o = p["orb_atr"]; days, today = sessions()
    t0 = pd.Timestamp(f"{today} 09:31", tz=ET).tz_convert("UTC")
    mk = lambda rows: make_bars(days, today, rows)
    # long fill 20000, SL 19990 (10 pts) -> TP 20015; +1x stop reached but the stop never moves
    rows = [(20000, 20003, 19995, 20001), (20001, 20012, 19998, 20010), (20010, 20011, 19991, 19995)]
    msg = orb.manage_advice(mk(rows), 1, 20000.0, t0, 19990.0, o)
    assert msg.startswith("Open.") and "SL 19990.00" in msg and "TP 20015.00" in msg and "No breakeven" in msg
    msg = orb.manage_advice(mk(rows + [(19995, 19996, 19990, 19992)]), 1, 20000.0, t0, 19990.0, o)
    assert msg.startswith("Stop 19990.00 was touched")
    msg = orb.manage_advice(mk(rows[:2] + [(20010, 20015.25, 20005, 20014)]), 1, 20000.0, t0, 19990.0, o)
    assert msg.startswith("Target 20015.00 traded through")
    msg = orb.manage_advice(mk(rows[:1] + [(20001, 20005, 19989, 19990)]), 1, 20000.0, t0, 19990.0, o)
    assert msg.startswith("Stop 19990.00")
    # target rounded out; short mirror
    assert "TP 20014.75" in orb.manage_advice(mk(rows[:1]), 1, 20000.0, t0, 19990.25, o)   # 1.5 x 9.75 -> 14.75
    assert "TP 19985.00" in orb.manage_advice(mk(rows[:1]), -1, 20000.0, t0, 20010.0, o)
    assert "TP 19980.00" in orb.manage_advice(mk(rows[:1]), -1, 20000.0, t0, 20010.0, o, target=19980.0)
    with pytest.raises(ValueError):
        orb.manage_advice(mk(rows[:1]), 1, 20000.0, t0, 20010.0, o)


def test_one_order_at_a_time_and_win_ends_day(p):
    # reclaim 10:20, LMT 20009.25 SL 20019 TP 19994.5; next bar fills and re-sweeps (high 20017 < SL) + reclaims
    refill = (20004, 20017, 20000, 20002)
    pl = plan(p, RANGE + SHORT + [refill])
    assert len(pl.signals) == 1 and any("ignored" in n for n in pl.notes)
    # filled, then TP traded through -> one win and done: later reclaim not reported
    pl = plan(p, RANGE + SHORT + [refill, (20002, 20003, 19990, 19995), FILL, LONG])
    assert len(pl.signals) == 1 and pl.last.order_status.startswith("filled, exited target")
    # filled, stopped -> a later setup is still reported
    pl = plan(p, RANGE + SHORT + [refill, (20002, 20019, 20000, 20005), FILL, LONG])
    assert len(pl.signals) == 2 and pl.signals[0].order_status.startswith("filled, exited stop")
