import numpy as np
import pandas as pd
import pytest

from brooks.config import load_params
from brooks.data.loader import tag_sessions


def make_bars(n_days=15, seed=1):
    """Synthetic 5-min MNQ-like bars, 23h/day, with regime-switching drift (no market data)."""
    rng = np.random.default_rng(seed)
    idx = []
    start = pd.Timestamp("2024-03-04 18:00", tz="America/New_York")
    for d in range(n_days):
        day0 = start + pd.Timedelta(days=d)
        if day0.weekday() in (4, 5):  # skip Fri/Sat evening starts
            continue
        idx.extend(pd.date_range(day0, day0 + pd.Timedelta(hours=22, minutes=55), freq="5min"))
    idx = pd.DatetimeIndex(idx).tz_convert("UTC")
    n = len(idx)
    drift = np.repeat(rng.choice([-1.2, 0.0, 1.2], size=n // 30 + 1), 30)[:n]
    ret = drift + rng.normal(0, 6, n)
    close = 18000 + np.cumsum(ret)
    open_ = np.r_[close[0], close[:-1]]
    hi = np.maximum(open_, close) + np.abs(rng.normal(0, 3, n))
    lo = np.minimum(open_, close) - np.abs(rng.normal(0, 3, n))
    q = lambda x: np.round(x * 4) / 4
    return pd.DataFrame({"open": q(open_), "high": q(hi), "low": q(lo), "close": q(close),
                         "volume": 100.0}, index=idx)


@pytest.fixture(scope="session")
def params():
    return load_params()


@pytest.fixture(scope="session")
def bars():
    return tag_sessions(make_bars())
