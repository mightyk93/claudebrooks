"""OHLCV loading, resampling and session tagging.

Conventions
- Index: bar OPEN time, tz-aware UTC (Databento ts_event convention).
- A bar with open time t is closed (usable) at t + bar length.
- Continuous contract: built by brooks.data.unpack (prior-day volume roll,
  difference back-adjusted; see docs/P0_data_checks.md).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from brooks.config import ROOT

ET = "America/New_York"
HOLDOUT_DIR = (ROOT / "data" / "holdout").resolve()

# Session windows in ET (start inclusive, end exclusive). Trading day starts 18:00 ET.
SESSIONS = {
    "asia": ("18:00", "03:00"),
    "london": ("03:00", "09:30"),
    "rth": ("09:30", "16:15"),
}


def _guard_holdout(path: Path, allow_holdout: bool) -> None:
    p = Path(path).resolve()
    if HOLDOUT_DIR in p.parents or p == HOLDOUT_DIR:
        if not allow_holdout:
            raise PermissionError(
                "Holdout data is locked (CLAUDE.md rule 3). It runs only from "
                "`python -m brooks.freeze`, which the user triggers after the validation gate passes."
            )


def load_ohlcv(path: str | Path, allow_holdout: bool = False) -> pd.DataFrame:
    """Load CSV/Parquet with a timestamp column (ts_event / timestamp / ts) + OHLCV."""
    path = Path(path)
    _guard_holdout(path, allow_holdout)
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    ts_col = next(c for c in ("ts_event", "timestamp", "ts", "datetime") if c in df.columns)
    df[ts_col] = pd.to_datetime(df[ts_col], utc=True)
    df = df.set_index(ts_col).sort_index()
    df.index.name = "ts"
    cols = ["open", "high", "low", "close"] + (["volume"] if "volume" in df.columns else [])
    return df[cols].astype(float)


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Resample to `rule` (e.g. '5min'). Labels = bar open time."""
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in df.columns:
        agg["volume"] = "sum"
    out = df.resample(rule, label="left", closed="left").agg(agg)
    return out.dropna(subset=["open"])


def _in_window(t: pd.Series, start: str, end: str) -> pd.Series:
    s, e = pd.Timestamp(start).time(), pd.Timestamp(end).time()
    if s < e:
        return (t >= s) & (t < e)
    return (t >= s) | (t < e)  # wraps midnight


def tag_sessions(df: pd.DataFrame) -> pd.DataFrame:
    """Add et (ET timestamp), trading_date, session columns."""
    out = df.copy()
    et = out.index.tz_convert(ET)
    out["et"] = et
    out["trading_date"] = (et + pd.Timedelta(hours=6)).date  # 18:00 ET rolls to next day
    t = pd.Series(et.time, index=out.index)
    sess = pd.Series("other", index=out.index)
    for name, (s, e) in SESSIONS.items():
        sess[_in_window(t, s, e)] = name
    out["session"] = sess.values
    return out
