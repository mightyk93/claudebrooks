"""Paper ORB fade advisor, rules v0.9 (rulebook §3b)."""
import pandas as pd
import pytest

from brooks.config import load_params
from brooks.paper import orb

ET = "America/New_York"
RANGE = [(20000, 20010, 19990, 20002)] + [(20002, 20005, 19995, 20000)] * 7      # 09:30-10:05: H 20010 L 19990
FILL = (20000, 20004, 19996, 20001)                                             # inside, no cross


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


def test_params_are_v09(p):
    o = p["orb_atr"]
    assert o["max_range_atr"] is None and o.get("kill_stale_bars") is None
    assert (o["r_atr"], o["stop_r"], o["target_r"], o["breakeven_at_r"], o["breakeven_to_r"]) == (0.10, 1.5, 4.0, 2.0, 0.5)


def test_range_needs_last_range_bar(p):
    assert plan(p, RANGE[:-1]).status == "no_range_yet"
    pl = plan(p, RANGE)
    assert pl.status == "waiting" and (pl.orh, pl.orl) == (20010, 19990)


def test_reclaim_short_levels(p):
    bars = RANGE + [(20008, 20015, 20006, 20012),        # 10:10 trades above, closes outside -> arms short
                    (20012, 20013, 20003, 20004)]        # 10:15 closes inside -> reclaim
    pl = plan(p, bars, atr=100.0)                         # 1R = 10 pts
    assert pl.status == "signal" and len(pl.signals) == 1
    s = pl.last
    assert s.side == -1 and s.reclaim_close.tz_convert(ET).strftime("%H:%M") == "10:20"
    assert s.limit == pytest.approx(20009.25)             # 20004 + 0.65*8 = 20009.2 -> tick
    assert s.stop == pytest.approx(20024.25) and s.target == pytest.approx(19969.25)
    assert s.be_trigger == pytest.approx(19989.25) and s.be_stop == pytest.approx(20004.25)
    assert s.cancel_at - s.reclaim_close == pd.Timedelta(minutes=15)
    assert pl.R == pytest.approx(10) and pl.stop_pts == pytest.approx(15) and pl.qty == 3   # 175/30 -> capped at 3
    txt = orb.alert_text(pl, p)
    assert "SHORT" in txt and "LMT 20009.25" in txt and "−$90 (−1.5R)" in txt and "+$240 (+4R)" in txt


def test_reclaim_same_bar_long(p):
    bars = RANGE + [(19992, 19996, 19985, 19995)]        # 10:10 trades below and closes inside
    s = plan(p, bars).last
    assert s.side == 1 and s.limit == pytest.approx(19993.0)   # 19995 - 0.65*3 = 19993.05 -> tick
    assert s.stop == pytest.approx(19978.0) and s.target == pytest.approx(20033.0)


def test_no_signal_while_still_outside_and_range_bars_ignored(p):
    bars = [(20000, 20010, 19990, 20002), (20002, 20020, 19995, 20000)] + RANGE[2:]   # cross inside range window
    assert plan(p, bars).status == "waiting"
    bars = RANGE + [(20008, 20015, 20006, 20012), (20012, 20016, 20011, 20014)]      # stays outside
    assert plan(p, bars).status == "waiting"


def test_qty_and_size_zero(p):
    bars = RANGE + [(19992, 19996, 19985, 19995)]
    assert plan(p, bars, atr=200.0).qty == 2                # stop 30 pts = $60 -> floor(175/60) = 2
    pl = plan(p, bars, atr=600.0)                           # stop 90 pts = $180 > $175
    assert pl.qty == 0 and pl.status == "signal"
    assert "size 0: stop $180 > risk $175" in orb.alert_text(pl, p)


def test_no_signal_after_last_close(p):
    n_fill = (12 * 60 + 55 - (10 * 60 + 10)) // 5          # filler bars 10:10 .. 12:50 (last closes 12:55)
    base = RANGE + [FILL] * n_fill
    ok = plan(p, base + [(19992, 19996, 19985, 19995)])    # bar 12:55, closes 13:00 -> allowed
    assert ok.status == "signal" and ok.last.reclaim_close.tz_convert(ET).strftime("%H:%M") == "13:00"
    late = plan(p, base + [FILL, (19992, 19996, 19985, 19995)])   # bar 13:00, closes 13:05 -> too late
    assert late.status == "no_signal_window_closed" and not late.signals


def test_forming_bar_ignored(p, tmp_path):
    days, today = sessions()
    bars = RANGE + [(19992, 19996, 19985, 19995)]
    b = make_bars(days, today, bars)
    assert orb.plan_today(b.iloc[:-1], today, p, atr=100.0).status == "waiting"
    f = tmp_path / "bars.csv"
    b.reset_index().assign(ts=lambda d: d.ts.map(lambda x: int(x.timestamp()))).to_csv(f, index=False)
    now = pd.Timestamp(f"{today} 10:13", tz=ET).tz_convert("UTC")            # 10:10 bar still forming
    lb = orb.load_bars(str(f), now)
    assert lb.index[-1].tz_convert(ET).strftime("%H:%M") == "10:05"
    assert orb.plan_today(lb, today, p, atr=100.0).status == "waiting"
    lb = orb.load_bars(str(f), now + pd.Timedelta(minutes=2))
    assert orb.plan_today(lb, today, p, atr=100.0).status == "signal"


def test_order_status_target_first(p):
    bars = RANGE + [(19992, 19996, 19985, 19995), (19995, 20040, 19994, 20030)]   # reaches TP 20033 first
    assert plan(p, bars).last.order_status == "cancelled_target"
    bars = RANGE + [(19992, 19996, 19985, 19995), (19995, 19998, 19990, 19996)]   # trades 19992.75 or lower
    assert plan(p, bars).last.order_status == "traded_through"


def test_atr_is_causal_and_needs_history():
    days, today = sessions()
    b = make_bars(days, today, RANGE)
    a1 = orb.daily_atr(b, today, 14)
    assert a1 is not None and a1 > 0
    assert orb.daily_atr(make_bars(days[:5], today, RANGE), today, 14) is None
    b3 = make_bars(days, today, [(20000, 21000, 19000, 20002)] * 3)
    assert orb.daily_atr(b3, today, 14) == pytest.approx(a1)


def test_manage_be_move(p):
    o = p["orb_atr"]; days, today = sessions()
    t0 = pd.Timestamp(f"{today} 09:31", tz=ET).tz_convert("UTC")
    mk = lambda rows: make_bars(days, today, rows)
    # long fill 20000, R 10: SL 19985, BE at 20020 -> SL 20005, TP 20040
    rows = [(20000, 20003, 19995, 20001), (20001, 20022, 19998, 20018)]
    msg = orb.manage_advice(mk(rows), 1, 20000.0, t0, 10.0, o)
    assert "BE rule active" in msg and "SL 20005.00" in msg
    msg = orb.manage_advice(mk(rows + [(20018, 20019, 20004, 20006)]), 1, 20000.0, t0, 10.0, o)
    assert msg.startswith("BE stop 20005.00 was touched")
    msg = orb.manage_advice(mk(rows[:1] + [(20001, 20010, 19984, 19990)]), 1, 20000.0, t0, 10.0, o)
    assert msg.startswith("Stop 19985.00")
    msg = orb.manage_advice(mk(rows + [(20018, 20041, 20010, 20040)]), 1, 20000.0, t0, 10.0, o)
    assert "Target 20040.00" in msg
    # short mirror: fill 20000 -> BE at 19980, SL to 19995
    rows = [(20000, 20003, 19995, 19999), (19999, 20001, 19978, 19982)]
    assert "SL 19995.00" in orb.manage_advice(mk(rows), -1, 20000.0, t0, 10.0, o)


def test_one_order_at_a_time_and_win_ends_day(p):
    short = [(20008, 20015, 20006, 20012), (20012, 20013, 20003, 20004)]          # reclaim 10:20, LMT 20009.25
    pl = plan(p, RANGE + short + [(20004, 20011, 20000, 20002)])                   # fills, re-arms + reclaims
    assert len(pl.signals) == 1 and any("ignored" in n for n in pl.notes)
    # filled, then TP 19969.25 traded through -> one win and done: later reclaim not reported
    pl = plan(p, RANGE + short + [(20004, 20011, 20000, 20002), (20002, 20003, 19960, 19965),
                                  FILL, (19992, 19996, 19985, 19995)])
    assert len(pl.signals) == 1 and pl.last.order_status.startswith("filled, exited target")
