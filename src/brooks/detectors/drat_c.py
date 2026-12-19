"""DRAT_C: SSL sweep + bullish order block + TRAMA20 reclaim (Drat PDF component 2 / SMC). PORT; rejected in-sample.

Sources  strategies/drat_c_ssl_ob_sweep/README.md, strategies/drat_trama_shared/09_trama_filter_ob_liquidity.py (`setup_c`,
         `atr14`, `day_levels`), 10_b200_validation.py (`_setup_c_variant`, LuxAlgo-style OB). Cockpit: k:'drat_c'.

Rules as ported (long; shorts = exact mirror via run_both_sides)
  Swings   3-bar fractal lows/highs (drat_c.fractal bars each side), confirmed drat_c.fractal bars later; kept
           drat_c.swing_keep_bars (288 = 24 h on 5m). BSL (swing highs) removed once traded through.
  SSL      active swing lows + prior RTH day low (PDL) + overnight low (18:00-09:30 ET, known from 09:30, RTH only);
           PDL/ONL count once per day until swept; a swing low is removed once traded through.
  Sweep    bar trades below an SSL level and closes back above the highest level swept; sweep bar OPEN time in
           [drat_c.start_et, drat_c.end_et) ET. Starts a pending setup (sweep low, OB flag).
  OB       bullish order block on a break of structure: the bar closes above the last confirmed swing high (previous
           close at/below it) with body >= drat_c.bos_body_atr x ATR14 (Wilder EWM of TR, as the original).
           drat_c.ob_mode "last_down": last down candle in the drat_c.ob_lookback bars before the break (C2, 09);
           "lux": lowest-low candle since the last swing low (C2 LuxAlgo-style, 10). Zone [low, high], removed on a
           close below its low.
  Trigger  within drat_c.trigger_bars bars of the sweep (same trading date, no low below the sweep low): first close
           above TRAMA20 (drat_c.trama_fast). drat_c.need_ob true = C2 (sweep low inside an active OB), false = C1.
  Target   TRAMA50 (drat_c.trama_target) if above the signal close + 1 tick, else the nearest active BSL above it;
           no target -> no trade.
  Entry    market at the next bar's open (entry = signal close). Stop = sweep low - drat_c.stop_ticks ticks.
Closed bars only: everything for bar i uses rows <= i.

Deviations from the original
  * The original chose the target against the NEXT bar's open (look-ahead for a detector); here the signal close.
  * Exit: original target = TRAMA50 / BSL price plus a 2 h time exit. The engine exits at drat_c.target_r x R
    (fixed mode); the price target is mm_target (scale mode) and info["tgt_px"]. No bars-held exit in the engine.
  * The original froze pending sweeps while a trade was open (`busy`); here setups during a trade are emitted and the
    engine skips them (no overlap), so a sweep pending during a trade is not carried past it.
  * Original sizing flat 10 MNQ (10/2 by stop <= 15 pts in 10_); engine uses project sizing. Market fills +1 tick slip.
  * The global entry window (filters.window_*_et, 09:30-11:30) still applies in the engine.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick
from brooks.detectors.drat_a import ET, bar_minutes, hm, trama


def _atr14(H, L, C, n):
    pc = np.r_[C[0], C[:-1]]
    tr = np.maximum.reduce([H - L, np.abs(H - pc), np.abs(L - pc)])
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def _day_levels(mins, td, L):
    """Prior RTH low and overnight low per bar. PDL is known at the day's first bar (prior day complete);
    ONL is only used on RTH bars (overnight session complete). Same as 09 `day_levels`."""
    rth = (mins >= 570) & (mins < 960)
    d = pd.DataFrame({"td": td, "l": L, "rth": rth, "on": ~rth & ((mins >= 1080) | (mins < 570))})
    rth_low = d[d.rth].groupby("td").l.min()
    on_low = d[d.on].groupby("td").l.min()
    dates = list(pd.unique(td))
    prev = {dt: (rth_low.get(dates[k - 1], np.nan) if k else np.nan) for k, dt in enumerate(dates)}
    pdl = np.array([prev[x] for x in td], dtype=float)
    onl = np.where(rth, np.array([on_low.get(x, np.nan) for x in td], dtype=float), np.nan)
    return pdl, onl


NAME = "DRAT_C"
BLOCK = "drat_c"


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q, tk = p[BLOCK], tick(p)
    O, H, L, C = (f[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    mins = bar_minutes(f)
    td = np.asarray((f.index.tz_convert(ET) + pd.Timedelta(hours=6)).date)
    n = len(C)
    t20, t50 = trama(C, int(q["trama_fast"])), trama(C, int(q["trama_target"]))
    atr = _atr14(H, L, C, int(q["atr_len"]))
    pdl, onl = _day_levels(mins, td, L)
    fr, keep, look = int(q["fractal"]), int(q["swing_keep_bars"]), int(q["ob_lookback"])
    start, end, trig = hm(q["start_et"]), hm(q["end_et"]), int(q["trigger_bars"])
    lux = q["ob_mode"] == "lux"
    lows, highs, obs = [], [], []
    last_sh, last_sl_idx = None, None
    swept_day, pend, out = {}, None, []
    for i in range(n):
        k = i - fr
        if k >= fr:
            if L[k] < L[k - fr:k].min() and L[k] < L[k + 1:i + 1].min():
                lows.append((L[k], i)); last_sl_idx = k
            if H[k] > H[k - fr:k].max() and H[k] > H[k + 1:i + 1].max():
                highs.append((H[k], i)); last_sh = H[k]
        lows = [x for x in lows if i - x[1] <= keep]
        highs = [x for x in highs if i - x[1] <= keep and H[i] <= x[0]]
        obs = [z for z in obs if C[i] >= z[0]]
        if i and last_sh is not None and C[i] > last_sh and C[i - 1] <= last_sh and C[i] - O[i] >= q["bos_body_atr"] * atr[i]:
            if lux:
                a = last_sl_idx if last_sl_idx is not None and last_sl_idx < i else max(i - look, 0)
                j = a + int(np.argmin(L[a:i])) if i > a else i - 1
                obs.append([L[j], H[j]])
            else:
                for j in range(i - 1, max(i - look - 1, 0), -1):
                    if C[j] < O[j]:
                        obs.append([L[j], H[j]]); break
            last_sh = None
        lv = [x[0] for x in lows]
        for key, val in (("pdl", pdl[i]), ("onl", onl[i])):
            if not np.isnan(val) and not swept_day.get((td[i], key)):
                lv.append(val)
        swept = [v for v in lv if L[i] < v]
        if swept:
            for key, val in (("pdl", pdl[i]), ("onl", onl[i])):
                if not np.isnan(val) and L[i] < val:
                    swept_day[(td[i], key)] = True
            lows = [x for x in lows if L[i] >= x[0]]
            if C[i] > max(swept) and start <= mins[i] < end:
                pend = (i, L[i], any(z[0] <= L[i] <= z[1] for z in obs))
        if pend:
            s, sl, ob_ok = pend
            if i - s > trig or td[i] != td[s] or L[i] < sl:
                pend = None
            elif C[i] > t20[i] and (ob_ok or not q["need_ob"]) and mins[i] < end:
                pend = None
                tgt = t50[i] if t50[i] > C[i] + tk else min([x[0] for x in highs if x[0] > C[i] + tk], default=np.nan)
                if np.isnan(tgt):
                    continue
                stop = sl - q["stop_ticks"] * tk
                out.append(Setup(NAME, 1, int(i), f.index[i], float(C[i]), float(stop), float(A[i]), str(reg[i]),
                                 float(htf[i]), mm_target=float(tgt),
                                 info={"order": "market", "tgt_px": float(tgt), "sweep_bar": int(s),
                                       "rr_orig": float((tgt - C[i]) / (C[i] - stop))}))
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=False)
