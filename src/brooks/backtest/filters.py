"""Setup filters from rulebook §4 and §6 (applied before simulation)."""
from __future__ import annotations

import pandas as pd

from brooks.detectors.common import Setup

ET = "America/New_York"
SETUP_BLOCKS = {"S1_H2L2": "s1_h2l2", "S2_WEDGE": "s2_wedge", "S3_FAILED_BO": "s3_failed_bo",
    "OR1_OPEN_REVERSAL": "or1_open_reversal", "OR2_BO_PULLBACK": "or2_bo_pullback"}


def _hm(s: str):
    return pd.Timestamp(s).time()


def apply_filters(setups: list[Setup], f: pd.DataFrame, p: dict,
                  news: pd.DataFrame | None = None) -> tuple[list[Setup], dict]:
    """Returns kept setups and a count of rejections by reason.

    news: DataFrame with columns ts (UTC) and event (FOMC, FOMC_MINUTES, NFP, CPI).
    """
    fl, od = p["filters"], p["orders"]
    bar = f.index.to_series().diff().median()
    w0, w1 = _hm(fl["window_start_et"]), _hm(fl["window_end_et"])
    blk = pd.Timedelta(minutes=fl["news_blackout_min"])
    ev_ts = pd.DatetimeIndex(news["ts"]) if news is not None and len(news) else pd.DatetimeIndex([], tz="UTC")
    open_skip_dates = set()
    if news is not None and fl["skip_open_bar_on_cpi_nfp"]:
        open_skip_dates = {t.tz_convert(ET).date() for t, e in zip(news["ts"], news["event"]) if e in ("CPI", "NFP")}
    kept, rej = [], {}

    def reject(reason):
        rej[reason] = rej.get(reason, 0) + 1

    for s in setups:
        close_et = (s.signal_ts + bar).tz_convert(ET)
        if not (w0 < close_et.time() <= w1):
            reject("time_window"); continue
        exempt = p.get(SETUP_BLOCKS.get(s.setup, ""), {}).get("allow_unclear", False)
        if s.regime == "unclear" and not fl["trade_unclear_context"] and not exempt:
            reject("unclear_context"); continue
        if s.risk_pts > od["max_stop_atr"] * s.atr:
            reject("stop_too_wide"); continue
        if close_et.date() in open_skip_dates and close_et.time() == (pd.Timestamp("09:35").time()):
            reject("cpi_nfp_open_bar"); continue
        work_start = s.signal_ts + bar
        work_end = work_start + od["entry_cancel_bars"] * bar
        if len(ev_ts) and ((ev_ts >= work_start - blk) & (ev_ts <= work_end + blk)).any():
            reject("news_blackout"); continue
        kept.append(s)
    return kept, rej
