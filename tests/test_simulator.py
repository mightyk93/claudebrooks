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
