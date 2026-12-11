"""Features from rulebook §1–2. Every feature at row i uses rows <= i only."""
from __future__ import annotations

import numpy as np
import pandas as pd

ET = "America/New_York"


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def atr(df: pd.DataFrame, n: int) -> pd.Series:
    prev_c = df["close"].shift(1)
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_c).abs(), (df["low"] - prev_c).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / n, adjust=False).mean()  # Wilder


def bar_quality(df: pd.DataFrame, p: dict) -> pd.DataFrame:
    bq = p["bar_quality"]
    rng = (df["high"] - df["low"]).replace(0, np.nan)
    out = pd.DataFrame(index=df.index)
    out["close_loc"] = ((df["close"] - df["low"]) / rng).fillna(0.5)
    out["body_ratio"] = ((df["close"] - df["open"]).abs() / rng).fillna(0.0)
    out["size_atr"] = (df["high"] - df["low"]) / df["atr"]
    bull = df["close"] > df["open"]
    bear = df["close"] < df["open"]
    size_ok = out["size_atr"].between(bq["size_min_atr"], bq["size_max_atr"])
    out["strong_bull"] = bull & (out["close_loc"] >= bq["strong_close_loc"]) & (out["body_ratio"] >= bq["strong_body_ratio"]) & size_ok
    out["strong_bear"] = bear & (out["close_loc"] <= 1 - bq["strong_close_loc"]) & (out["body_ratio"] >= bq["strong_body_ratio"]) & size_ok
    # Signal bar: trend bar in direction, close-location rule, not a doji (body >= strong_body_ratio)
    out["bull_signal"] = bull & (out["close_loc"] >= bq["strong_close_loc"]) & (out["body_ratio"] >= bq["strong_body_ratio"])
    out["bear_signal"] = bear & (out["close_loc"] <= 1 - bq["strong_close_loc"]) & (out["body_ratio"] >= bq["strong_body_ratio"])
    out["climax"] = out["size_atr"] > bq["size_max_atr"]
    return out


def regime(df: pd.DataFrame, p: dict) -> pd.Series:
    """trend / range / unclear from EMA crosses and bar overlap over the lookback. [G]

    overlap_i = overlap of bar i with bar i-1, as a fraction of bar i's range.
    """
    c = p["context"]
    n = c["regime_lookback"]
    side = np.sign(df["close"] - df["ema"])
    crosses = (side != side.shift(1)).astype(float)
    crosses.iloc[0] = 0.0
    n_cross = crosses.rolling(n, min_periods=n).sum()
    ov = (np.minimum(df["high"], df["high"].shift(1)) - np.maximum(df["low"], df["low"].shift(1))).clip(lower=0)
    ov_frac = (ov / (df["high"] - df["low"]).replace(0, np.nan)).fillna(1.0)
    overlap = ov_frac.rolling(n, min_periods=n).mean()
    out = pd.Series("unclear", index=df.index)
    out[(n_cross <= c["trend_max_ema_crosses"]) & (overlap < c["trend_max_overlap"])] = "trend"
    out[(n_cross >= c["range_min_ema_crosses"]) | (overlap >= c["range_min_overlap"])] = "range"
    out[n_cross.isna()] = "unclear"
    return out, n_cross, overlap


def htf_bias(df: pd.DataFrame, p: dict, rule: str = "15min") -> pd.Series:
    """+1 long / -1 short / 0 from the last CLOSED 15-min bar vs its EMA20. [C]"""
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    h = df[["open", "high", "low", "close"]].resample(rule, label="left", closed="left").agg(agg).dropna()
    h_ema = ema(h["close"], p["context"]["htf_ema_len"])
    bias = np.sign(h["close"] - h_ema)
    avail = pd.DataFrame({"avail": h.index + pd.Timedelta(rule), "bias": bias.values})
    bar_len = df.index.to_series().diff().median()
    left = pd.DataFrame({"close_time": df.index + bar_len})
    m = pd.merge_asof(left, avail, left_on="close_time", right_on="avail", direction="backward")
    return pd.Series(m["bias"].fillna(0).values, index=df.index)


def session_levels(df: pd.DataFrame) -> pd.DataFrame:
    """Key levels known at the RTH open: prior RTH, Globex, Asia, London high/low, day open.

    Expects tag_sessions() columns. Levels are NaN outside RTH.
    """
    out = pd.DataFrame(index=df.index)
    g = df.groupby(["trading_date", "session"])
    hi, lo = g["high"].max(), g["low"].min()
    dates = sorted(df["trading_date"].unique())
    prev = {d: dates[i - 1] for i, d in enumerate(dates) if i > 0}
    td = df["trading_date"]
    rth = df["session"] == "rth"

    def lookup(series, key_fn):
        return td.map(lambda d: series.get(key_fn(d), np.nan))

    for s in ("asia", "london"):
        out[f"{s}_high"] = lookup(hi, lambda d, s=s: (d, s)).where(rth)
        out[f"{s}_low"] = lookup(lo, lambda d, s=s: (d, s)).where(rth)
    out["globex_high"] = out[["asia_high", "london_high"]].max(axis=1)
    out["globex_low"] = out[["asia_low", "london_low"]].min(axis=1)
    out["prior_rth_high"] = lookup(hi, lambda d: (prev.get(d), "rth")).where(rth)
    out["prior_rth_low"] = lookup(lo, lambda d: (prev.get(d), "rth")).where(rth)
    first_open = df[rth].groupby("trading_date")["open"].first()
    out["day_open"] = td.map(first_open).where(rth)
    return out


LEVEL_PAIRS = [("asia_high", "asia_low"), ("london_high", "london_low"),
               ("globex_high", "globex_low"), ("prior_rth_high", "prior_rth_low")]


def build_features(df: pd.DataFrame, p: dict, with_levels: bool = True) -> pd.DataFrame:
    """df: 5-min OHLC (UTC index). Adds all rulebook features."""
    out = df.copy()
    out["ema"] = ema(out["close"], p["context"]["ema_len"])
    out["atr"] = atr(out, p["context"]["atr_len"])
    out = out.join(bar_quality(out, p))
    out["regime"], out["ema_crosses"], out["overlap"] = regime(out, p)
    out["htf_bias"] = htf_bias(out, p)
    if with_levels:
        if "trading_date" not in out.columns:
            from brooks.data.loader import tag_sessions
            out = tag_sessions(out)
        out = out.join(session_levels(out))
    return out
