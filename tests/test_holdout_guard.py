import pytest

from brooks.data.loader import HOLDOUT_DIR, load_ohlcv


def test_holdout_locked():
    with pytest.raises(PermissionError):
        load_ohlcv(HOLDOUT_DIR / "anything.csv")
