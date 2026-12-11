import pandas as pd

from brooks.backtest.simulator import simulate
from brooks.detectors.common import Setup


def _frame(rows, start="2024-03-05 14:30"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


def _setup(entry=100.25, stop=95.75):
    return Setup("S1_H2L2", 1, 0, pd.Timestamp("2024-03-05 14:30", tz="UTC"), entry, stop, 5.0, "trend", 1.0)


def test_target_hit(params):
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [101, 115, 100.5, 114.5]])
    t = simulate([_setup()], f, params)[0]
    assert t.exit_reason == "target"
    assert round(t.fill, 2) == 100.5          # entry + 1 tick slippage
    assert t.r_gross > 2.9


def test_stop_first_when_both_touched(params):
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [100, 115, 90, 100]])
    t = simulate([_setup()], f, params)[0]
    assert t.exit_reason == "stop"
    assert t.r_net < -1.0


def test_unfilled_order_cancelled(params):
    f = _frame([[99, 100, 96, 99.5], [99, 100, 98, 99], [99, 100, 98, 99], [99, 120, 98, 119]])
    assert simulate([_setup()], f, params) == []


def test_early_close_flattens_before_close(params):
    from datetime import date, time
    # 2024-11-29 (13:15 ET close): bars 12:50..13:05 ET; flat by 13:10 ET bar close
    idx = pd.date_range("2024-11-29 17:50", periods=5, freq="5min", tz="UTC")  # 12:50 ET start
    f = pd.DataFrame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [101, 102, 100.5, 101.5],
                      [101.5, 102, 101, 101.75], [101.75, 102, 101, 101.5]],
                     columns=["open", "high", "low", "close"], index=idx)
    s = Setup("S1_H2L2", 1, 0, idx[0], 100.25, 95.75, 5.0, "trend", 1.0)
    t = simulate([s], f, params, early_close={date(2024, 11, 29): time(13, 15)})[0]
    assert t.exit_reason == "time_stop"
    assert t.exit_ts.tz_convert("America/New_York").strftime("%H:%M") == "13:05"   # bar closing 13:10


def test_calendar_rule_matches_known_dates():
    from datetime import date, time
    from brooks.data.calendars import early_closes_by_rule
    r = early_closes_by_rule(2024)
    assert r[date(2024, 11, 29)] == time(13, 15) and r[date(2024, 7, 3)] == time(13, 15)
    assert r[date(2024, 6, 19)] == time(13, 0) and r[date(2024, 12, 24)] == time(13, 15)
    assert date(2021, 12, 24) not in early_closes_by_rule(2021)   # Christmas observed: closed


def test_s1_time_exit_after_2h(params):
    import copy
    q = copy.deepcopy(params); q["s1_h2l2"].update(time_exit_bars=24, be_after_closes=None)
    rows = [[99, 100, 96, 99.5], [100, 101, 99.5, 100.75]] + [[100.75, 101.5, 100.5, 101]] * 30
    t = simulate([_setup()], _frame(rows), q)[0]
    assert t.exit_reason == "time_exit"
    assert (t.exit_ts - t.entry_ts) == pd.Timedelta(minutes=5 * 23)


def test_s1_scratch_after_stall(params):
    import copy
    q = copy.deepcopy(params); q["s1_h2l2"].update(time_exit_bars=None, be_after_closes=6, be_offset_pts=0.5)
    # fill at bar 1, then 7 closes between stop 95.75 and entry 100.25, then a bar trading through 100.75
    rows = [[99, 100, 96, 99.5], [100, 100.5, 98, 98.5]] + [[98.5, 99.5, 97, 98]] * 7 + [[98, 101.5, 98, 101]]
    t = simulate([_setup()], _frame(rows), q)[0]
    assert t.exit_reason == "scratch_be" and t.exit == 100.75


def test_s1_c4_stop_beyond_shallow_pullback(params):
    """v0.4: shallow pullback (start->pullback >= 4x pullback) puts the stop beyond the pullback extreme."""
    from brooks.detectors import h2l2_breakout as s1
    import copy
    from conftest import make_bars
    from brooks.data.loader import tag_sessions
    bars = tag_sessions(make_bars(n_days=30, seed=11))
    on = s1.detect(bars, params)
    q = copy.deepcopy(params); q["s1_h2l2"]["shallow_pb_stop_ratio"] = None
    off = {(s.signal_idx, s.direction): s for s in s1.detect(bars, q)}
    for s in on:
        o = off[(s.signal_idx, s.direction)]
        i = s.info
        pb = abs(i["leg_extreme_px"] - i["pullback_extreme_px"])
        shallow = pb > 0 and abs(i["pullback_extreme_px"] - i["bo_start_px"]) >= 4 * pb
        assert (s.risk_pts >= o.risk_pts) and ((s.stop != o.stop) <= shallow)
