"""ICT_SB_NY_V2: the user's ICT Silver Bullet NY v2, AM only (ported 2026-12-19; REJECTED strategy, re-run only).

Source: strategies/user_ict_fvg_silver_bullet/backtest_v2.py (BASE = variant A rules, AM only) + README.md "v2 AM only".
Same scanner as ICT_FVG_SB (src/brooks/detectors/ict_fvg_sb.py, `scan`), params block `ict_sb_ny_v2`:

Pools     London (02:00-05:00) and pre-market (07:00-09:30) 15m session high/low + 15m 3-candle swings, + confirmed RTH 15m
          swings (09:30-15:45). No AM high/low pool (PM window removed).
Window    Sweep, MSS, FVG and signal all inside 09:30-11:30 ET (strict_window: no grace; the signal bar must close
          before 11:30). Setup also dies > max_bars_after_sweep bars after the sweep.
Sweep/MSS/FVG  As v1: sweep of a pool -> 5m close beyond the last confirmed 5m swing (body >= 1.5x avg body(20), candle
          in trade direction) -> latest FVG >= 4 pts after the sweep, up to the bar after the MSS, in discount/premium.
Entry     Limit entry_offset_pts (8) beyond the MSS level (below it for longs, above for shorts), rounded to the tick,
          placed at the close of the bar after the MSS bar; cancel after 15 min (entry_cancel_bars: 3).
Stop      2 pts beyond the sweep extreme; if not beyond the entry or 1 MNQ > $200, 2 pts beyond the FVG far edge; else skip.
Exit      target_r 2R, time_stop_et 11:30, no breakeven, no chop exit (as the source).

Deviations from the original:
- The one-time SL move (to 2 pts beyond the first new FVG after a new MSS + close beyond it) is NOT modelled: the engine
  has no such management. The source's own "no SL move" row: in-sample -$3,803 vs -$3,541 (SL moved in 19 of 145 trades).
- Limit fills on touch (source: 1 tick through); no cancel when the target trades before the fill.
- Day rules are the engine's (max 2 trades, 2 losses); no stop after a win / -$400 (source variant A = identical result).
- 5m swing series without the source's 1-bar look-ahead (see ict_fvg_sb.py); no "< 70 RTH bars" day filter.
- Sizing is the engine's project sizing.
Closed bars only: everything for bar i uses rows <= i.
"""
from __future__ import annotations

import pandas as pd

from brooks.detectors.common import Setup
from brooks.detectors.ict_fvg_sb import scan

NAME = "ICT_SB_NY_V2"
BLOCK = "ict_sb_ny_v2"


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return scan(df, p, BLOCK, NAME)
