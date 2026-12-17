"""Paper midday box breakout, EXPERIMENTAL rules v0.12 (rulebook §3c, params midday_box)."""
import pandas as pd
import pytest

from brooks.archive.paper import load_archive_params as load_params
from brooks.archive.paper import midday, orb

ET = "America/New_York"
MORNING = [(20000, 20002, 19998, 20000)] * 17 + [(20000, 20100, 19900, 20000)]   # 09:30-10:55 (10:55 bar is wide)
BOX = [(20000, 20010, 19995, 20000)] + [(20000, 20004, 19990, 20001)] + [(20001, 20005, 19996, 20000)] * 10  # 11:00-11:55
INSIDE = (20000, 20005, 19995, 20001)                     # from 12:00, closes inside the box (19990 - 20010)
UP = (20005, 20015, 20004, 20012)                         # closes above 20010 -> LONG
NEXT_UP = (20013, 20016, 20011, 20014)
DOWN = (19995, 19996, 19985, 19988)                       # closes below 19990 -> SHORT
NEXT_DN = (19987, 19989, 19980, 19983)
PRE = MORNING + BOX                                       # 30 bars: 09:30 - 11:55


def make_bars(days, today, today_bars):
    rows = []
    for d in days:
        for k in range(78):
            t = pd.Timestamp(f"{d} 09:30", tz=ET) + pd.Timedelta(minutes=5 * k)
            base = 20000 + (k % 5)
            rows.append((t.tz_convert("UTC"), base, base + 1, base - 1, base))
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


def plan(p, today_bars, atr=200.0, fomc=False):
    days, today = sessions()
    return midday.plan_midday(make_bars(days, today, today_bars), today, p, atr=atr, fomc=fomc)


def hm(ts):
    return ts.tz_convert(ET).strftime("%H:%M")


def test_params_are_v012(p):
    o = p["midday_box"]
    assert o["paper_only"] and (o["box_start_et"], o["box_end_et"], o["trigger_start_et"], o["last_trigger_close_et"]) == \
        ("11:00", "12:00", "12:00", "15:00")
    assert (o["max_box_atr"], o["stop_ticks_beyond_box"], o["target_x_stop"], o["risk_usd"], o["max_contracts"],
            o["trades_per_day"], o["entry"], o["fomc_no_entry_after_et"]) == (0.20, 1, 1.5, 175, 1, 1, "market_next_bar", "13:30")


def test_box_uses_11_to_1159_only(p):
    assert plan(p, PRE[:-1]).status == "waiting_box"          # 11:55 bar not closed yet
    pl = plan(p, PRE + [(20000, 20030, 19970, 20001)])         # 12:00 bar spikes both ways, closes inside
    assert (pl.box_high, pl.box_low) == (20010, 19990)        # neither the wide 10:55 bar nor the 12:00 bar counts
    assert pl.box_pts == 20 and pl.box_atr == pytest.approx(0.10) and pl.status == "waiting_trigger"


def test_width_filter(p):
    assert plan(p, PRE, atr=100.0).status == "waiting_trigger"          # 20 pts = exactly 0.20 ATR: valid
    pl = plan(p, PRE + [UP, NEXT_UP], atr=99.0)                          # 0.20 x 99 = 19.8 < 20
    assert pl.status == "box_too_wide" and pl.side == 0


def test_long_levels(p):
    pl = plan(p, PRE + [INSIDE, UP, NEXT_UP])
    assert pl.status == "signal" and pl.side == 1 and hm(pl.trigger_close) == "12:10" and pl.trigger_price == 20012
    assert pl.entry == 20013 and "20013.00" in pl.entry_ref
    assert pl.stop == pytest.approx(19989.75)                  # 1 tick below the box low
    assert pl.stop_pts == pytest.approx(23.25) and pl.risk_usd == pytest.approx(46.5) and pl.qty == 1
    assert pl.target_pts == pytest.approx(35.0) and pl.target == pytest.approx(20048.0)   # 1.5 x 23.25 = 34.875 -> out


def test_short_levels(p):
    pl = plan(p, PRE + [DOWN, NEXT_DN])
    assert pl.status == "signal" and pl.side == -1 and hm(pl.trigger_close) == "12:05"
    assert pl.entry == 19987 and pl.stop == pytest.approx(20010.25)
    assert pl.stop_pts == pytest.approx(23.25) and pl.target == pytest.approx(19952.0)


def test_entry_unknown_until_next_bar_closes(p):
    pl = plan(p, PRE + [UP])
    assert pl.status == "signal" and pl.entry is None and pl.entry_ref.startswith("market at next open")
    assert pl.stop_pts == pytest.approx(22.25)                 # estimated from the trigger close 20012
    assert "market at next open" in midday.alert_text(pl, p)


def test_stop_rounded_out_to_tick(p):
    o = p["midday_box"]
    lv = midday.levels(1, 20013.0, 20010.1, 19990.1, o)       # off-tick box (feed noise): floor then 1 tick
    assert lv["stop"] == pytest.approx(19989.75)
    lv = midday.levels(-1, 19987.0, 20010.1, 19990.1, o)      # ceil then 1 tick
    assert lv["stop"] == pytest.approx(20010.5)
    assert lv["target"] == pytest.approx(19987.0 - 35.25)     # 1.5 x 23.5 = 35.25


def test_first_close_outside_decides_the_day(p):
    pl = plan(p, PRE + [DOWN, NEXT_DN, (19983, 20020, 19980, 20015)])   # later close above is ignored
    assert pl.side == -1 and hm(pl.trigger_close) == "12:05"
    # skipped (size 0) first trigger also ends the day
    wide = [(20000, 20010, 19900, 20000)] + BOX[1:]                     # box 19900 - 20010 (110 pts)
    pl = plan(p, MORNING + wide + [UP, NEXT_UP, DOWN], atr=1000.0)
    assert pl.status == "skip" and pl.side == 1


def test_size_zero_above_risk(p):
    wide = [(20000, 20010, 19900, 20000)] + BOX[1:]
    pl = plan(p, MORNING + wide + [UP, NEXT_UP], atr=1000.0)           # stop 20013 - 19899.75 = 113.25 pts = $226.5
    assert pl.status == "skip" and pl.qty == 0 and pl.skip.startswith("size 0")
    assert "size 0" in midday.alert_text(pl, p)
    edge = [(20000, 20010, 19925.75, 20000)] + BOX[1:]                  # stop 19925.5 -> 87.5 pts = $175 exactly: allowed
    pl = plan(p, MORNING + edge + [UP, NEXT_UP], atr=1000.0)
    assert pl.status == "signal" and pl.qty == 1 and pl.risk_usd == pytest.approx(175.0)


def test_1500_cutoff(p):
    quiet = PRE + [INSIDE] * 35                                          # 12:00 - 14:50
    pl = plan(p, quiet + [UP, NEXT_UP])                                  # 14:55 bar closes 15:00: allowed
    assert pl.status == "signal" and hm(pl.trigger_close) == "15:00"
    pl = plan(p, quiet + [INSIDE, UP, NEXT_UP])                          # 15:00 bar closes 15:05: too late
    assert pl.status == "window_closed" and pl.side == 0
    assert plan(p, quiet + [INSIDE]).status == "window_closed"
    assert plan(p, quiet).status == "waiting_trigger"


def test_fomc_1330_cutoff(p):
    quiet = PRE + [INSIDE] * 17                                          # 12:00 - 13:20
    assert plan(p, quiet + [UP, NEXT_UP], fomc=True).status == "signal"  # closes 13:30
    late = quiet + [INSIDE, UP, NEXT_UP]                                 # closes 13:35
    assert plan(p, late).status == "signal"
    pl = plan(p, late, fomc=True)
    assert pl.status == "window_closed" and pl.cutoff_et == "13:30" and any("13:30" in n for n in pl.notes)


def _write_1m(tmp_path, today, five_min_bars, tweak=None):
    """Expand 5m bars to 1m bars (same 5m OHLC); tweak(minute_ET, row) may edit single 1m bars."""
    rows = []
    for k, (o, h, l, c) in enumerate(five_min_bars):
        for i in range(5):
            t = pd.Timestamp(f"{today} 09:30", tz=ET) + pd.Timedelta(minutes=5 * k + i)
            r = [o if i == 0 else c, h, l, c]
            if tweak: r = tweak(t.strftime("%H:%M"), r)
            rows.append((int(t.timestamp()), *r))
    f = tmp_path / "bars1m.csv"
    pd.DataFrame(rows, columns=["time", "open", "high", "low", "close"]).to_csv(f, index=False)
    return str(f)


def test_forming_bar_ignored_1m(p, tmp_path):
    days, today = sessions()
    flat = (20000, 20004, 19996, 20000)

    def tweak(m, r):
        if m == "11:59": return [r[0], 20010, r[2], r[3]]                # box high set by the LAST 1m bar of the box
        if m == "12:04": return [20008, 20013, 20007, 20012]             # only the last 1m bar of 12:00-12:05 breaks out
        return r
    f = _write_1m(tmp_path, today, MORNING[:-1] + [flat] + [flat] * 12 + [(20000, 20009, 19995, 20008), NEXT_UP], tweak)
    at = lambda s: pd.Timestamp(f"{today} {s}", tz=ET).tz_convert("UTC")
    run = lambda s: midday.plan_midday(orb.load_bars(f, at(s)), today, p, atr=200.0)
    assert run("11:59:30").status == "waiting_box"                       # 11:59 1m bar still forming
    pl = run("12:00")
    assert pl.status == "waiting_trigger" and pl.box_high == 20010 and pl.box_low == 19996
    assert run("12:04:30").status == "waiting_trigger"                   # 12:04 1m bar forming: no look-ahead
    pl = run("12:05")
    assert pl.status == "signal" and pl.side == 1 and pl.entry is None
    pl = run("12:10")
    assert pl.entry == 20013 and pl.stop == pytest.approx(19995.75)


def test_forming_5m_bar_ignored(p):
    days, today = sessions()
    b = make_bars(days, today, PRE + [INSIDE, UP])
    assert midday.plan_midday(b.iloc[:-1], today, p, atr=200.0).status == "waiting_trigger"


def test_atr_default_matches_orb(p):
    days, today = sessions()
    b = make_bars(days, today, PRE)
    pl = midday.plan_midday(b, today, p)
    assert pl.atr == pytest.approx(orb.daily_atr(b, today, p["orb_atr"]["atr_sessions"]))


def test_cli_midday(p, tmp_path, capsys, monkeypatch):
    import sys
    from brooks.archive.paper import __main__ as cli
    days, today = sessions()
    b = make_bars(days, today, PRE + [UP, NEXT_UP])
    f = tmp_path / "b.csv"
    b.reset_index().assign(ts=lambda d: d.ts.map(lambda x: int(x.timestamp()))).to_csv(f, index=False)
    now = pd.Timestamp(f"{today} 13:00", tz=ET).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M")
    monkeypatch.setattr(sys, "argv", ["brooks.archive.paper", "midday", "--bars", str(f), "--now", now, "--atr", "200"])
    cli.main()
    out = capsys.readouterr().out
    assert "EXPERIMENTAL" in out and "SIGNAL: LONG" in out and "SL  19989.75" in out
