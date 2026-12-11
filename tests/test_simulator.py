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
