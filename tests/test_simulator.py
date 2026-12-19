import copy

import pandas as pd

from brooks.backtest.simulator import be_buffer_pts, simulate
from brooks.detectors.common import Setup

T0 = "2024-03-05 14:30"


def _frame(rows, start=T0, freq="5min"):
    idx = pd.date_range(start, periods=len(rows), freq=freq, tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


def _setup(entry=100.25, stop=95.75):
    return Setup("TEST", 1, 0, pd.Timestamp(T0, tz="UTC"), entry, stop, 5.0, "trend", 1.0)


def test_target_hit(params):
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [101, 115, 100.5, 114.5]])
    t = simulate([_setup()], f, params, mode="fixed")[0]
    assert t.exit_reason == "target"
    assert round(t.fill, 2) == 100.5          # entry + 1 tick slippage
    assert t.r_gross > 2.9
    assert t.hold_min > 0


def test_stop_first_when_both_touched_without_1m(params):
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [100, 115, 90, 100]])
    t = simulate([_setup()], f, params, mode="fixed")[0]
    assert t.exit_reason == "stop" and not t.resolved_1m
    assert t.r_net < -1.0


def _m1_for(f, sub):
    """Flat 1m bars for every 5m bar, with `sub` replacing the five 1m bars of 5m bar index k."""
    rows, idx = [], []
    for k, (ts, r) in enumerate(f.iterrows()):
        bars = sub.get(k) or [[r.open, r.high, r.low, r.close]] * 5
        rows += bars
        idx += list(pd.date_range(ts, periods=5, freq="1min"))
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=pd.DatetimeIndex(idx))


def test_1m_resolves_target_before_stop(params):
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [100, 115, 90, 100]])
    # inside bar 2: rally to 115 first, then the drop to 90
    m1 = _m1_for(f, {2: [[100, 105, 100, 105], [105, 115, 104, 114], [114, 114, 95, 96], [96, 96, 90, 91], [91, 100, 91, 100]]})
    t = simulate([_setup()], f, params, mode="fixed", m1=m1)[0]
    assert t.exit_reason == "target" and t.resolved_1m


def test_1m_same_minute_is_stop_first(params):
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [100, 115, 90, 100]])
    m1 = _m1_for(f, {2: [[100, 115, 90, 100]] + [[100, 100, 100, 100]] * 4})
    t = simulate([_setup()], f, params, mode="fixed", m1=m1)[0]
    assert t.exit_reason == "stop"


def test_scale_breakeven_has_cost_buffer(params):
    buf = be_buffer_pts(params)
    assert buf == 1.0          # $1.20 / $2 = 0.6 pt + 1 tick = 0.85 -> 1.00 pt (4 ticks)
    # fill 100.50; 1R = 4.5 -> t1 = 104.75; then back down through BE (fill + 1.0 = 101.50)
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [101, 105, 100.8, 104], [104, 104, 101, 101.25]])
    t = simulate([_setup()], f, params, mode="scale")[0]
    assert t.exit_reason == "breakeven"
    assert t.exit == 101.5 - 0.25                     # BE stop - 1 tick slippage
    assert t.r_net > 0                                 # breakeven exit nets >= 0 after costs


def test_unfilled_order_cancelled(params):
    f = _frame([[99, 100, 96, 99.5], [99, 100, 98, 99], [99, 100, 98, 99], [99, 120, 98, 119]])
    assert simulate([_setup()], f, params) == []


def test_early_close_flattens_before_close(params):
    from datetime import date, time
    idx = pd.date_range("2024-11-29 17:50", periods=5, freq="5min", tz="UTC")  # 12:50 ET start
    f = pd.DataFrame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [101, 102, 100.5, 101.5],
                      [101.5, 102, 101, 101.75], [101.75, 102, 101, 101.5]],
                     columns=["open", "high", "low", "close"], index=idx)
    s = Setup("TEST", 1, 0, idx[0], 100.25, 95.75, 5.0, "trend", 1.0)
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


def test_no_buffer_when_disabled(params):
    q = copy.deepcopy(params); q["orders"]["be_cost_buffer"] = False
    f = _frame([[99, 100, 96, 99.5], [100, 101, 99.5, 100.75], [101, 105, 100.8, 104], [104, 104, 100, 100.25]])
    t = simulate([_setup()], f, q, mode="scale")[0]
    assert t.exit_reason == "breakeven" and t.exit == 100.25   # fill 100.50 - 1 tick


def _orb_setup(entry=100.25, stop=95.75):
    return Setup("ORB30_3R", 1, 0, pd.Timestamp(T0, tz="UTC"), entry, stop, 5.0, "trend", 1.0)


def test_time_breakeven_stop_when_in_profit(params):
    p = copy.deepcopy(params); p["orb30"]["be_after_min"] = 60
    rows = [[99, 100, 96, 99.5], [100, 101, 99.5, 100.75]] + [[103, 104, 102.5, 103]] * 13 + [[103, 103, 99, 99.5]]
    t = simulate([_orb_setup()], _frame(rows), p, mode="fixed")[0]
    assert t.exit_reason == "time_be" and abs(t.r_net) < 0.1     # out near entry + costs, not at the -1R stop


def test_time_breakeven_resting_exit_when_under_water(params):
    p = copy.deepcopy(params); p["orb30"]["be_after_min"] = 60
    rows = [[99, 100, 96, 99.5], [100, 101, 99.5, 100.75]] + [[98, 99, 97.5, 98]] * 13 + [[98, 102, 97.5, 101.5]]
    t = simulate([_orb_setup()], _frame(rows), p, mode="fixed")[0]
    assert t.exit_reason == "time_be" and abs(t.r_net) < 0.1
