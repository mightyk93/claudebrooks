"""DRAT_A: Heikin-Ashi doji reversal (Drat PDF "The Setup", pp. 10-12). PORT of research that was rejected (no edge).

Sources  strategies/drat_a_ha_doji_reversal/README.md (+ refine_sharpe/), strategies/drat_trama_shared/08_trama_feasibility.py
         (`trama`, `heikin`, `setup_a`). Cockpit History: k:'drat_a' (Rejected, -$23 to -$49/day in-sample).

Rules as ported (long; shorts = exact mirror via run_both_sides)
  Heikin-Ashi candles on the 5m bars (all sessions, recursive from the first bar of the input).
  Prior    >= drat_a.prior_min of the previous drat_a.prior_len HA candles are bearish (HA close < HA open).
  Signal   the current HA candle is a doji: HA range > 0 and |HA body| <= drat_a.doji_body_pct x HA range.
  Window   signal bar OPEN time in [drat_a.start_et, drat_a.end_et) ET (original 09:35-15:00).
  Target   needs a TRAMA(20/50/200) above entry + 1 tick (nearest one = the original's price target).
  Entry    stop order drat_a.entry_ticks above the doji's HA high, valid for the next bar only (entry_cancel_bars 1).
  Stop     drat_a.stop_ticks below the doji's HA low.
TRAMA (LuxAlgo Trend Regularity Adaptive MA) on 5m closes, recursive and causal: value at bar i uses closes <= i.
Closed bars only: everything for bar i uses rows <= i.

Deviations from the original (engine exits / sizing, by design of the port)
  * Exit: the original exited at the nearest TRAMA price (a variable R). The engine's fixed mode exits at
    drat_a.target_r x R; the TRAMA price is passed as mm_target (used by the engine's scale mode) and info["tgt_px"].
  * Original flat at 15:50 -> drat_a.time_stop_et 15:50; global flat 15:55, news blackout, 2 trades / 2 losses a day.
  * Original sizing floor(125/((risk+0.5)*2)) MNQ (max 30); the engine applies project sizing (not changed here).
  * The global entry window (filters.window_*_et, 09:30-11:30) still applies in the engine; the original traded to 15:00.
  * The original skipped a signal if the next bar was another trading date; here the engine's entry loop does that.
  * refine_sharpe filters (news skip, EMA20 trend, TRAMA200, min stop) are not ported: all 48 configs were negative.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from brooks.detectors.common import Setup, run_both_sides, tick

NAME = "DRAT_A"
BLOCK = "drat_a"
ET = "America/New_York"


def hm(s: str) -> int:
    t = pd.Timestamp(s)
    return t.hour * 60 + t.minute


def trama(src: np.ndarray, length: int) -> np.ndarray:
    """LuxAlgo TRAMA, identical to drat_trama_shared/08 `trama` (trailing windows + recursion = causal)."""
    hi = pd.Series(src).rolling(length).max().to_numpy()
    lo = pd.Series(src).rolling(length).min().to_numpy()
    hh = np.r_[0, np.diff(hi)] > 0
    ll = np.r_[0, np.diff(lo)] < 0
    tc = pd.Series((hh | ll).astype(float)).rolling(length).mean().fillna(0).to_numpy() ** 2
    out = np.empty_like(src)
    out[0] = src[0]
    for i in range(1, len(src)):
        out[i] = out[i - 1] + tc[i] * (src[i] - out[i - 1])
    return out


def heikin(o, h, l, c):
    """Heikin-Ashi (open, high, low, close), identical to 08 `heikin` (recursive, causal)."""
    hc = (o + h + l + c) / 4
    ho = np.empty_like(o)
    ho[0] = (o[0] + c[0]) / 2
    for i in range(1, len(o)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    return ho, np.maximum.reduce([h, ho, hc]), np.minimum.reduce([l, ho, hc]), hc


def bar_minutes(f: pd.DataFrame) -> np.ndarray:
    et = f.index.tz_convert(ET)
    return np.asarray(et.hour * 60 + et.minute)


def _detect_long(f: pd.DataFrame, p: dict) -> list[Setup]:
    q, tk = p[BLOCK], tick(p)
    O, H, L, C = (f[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    A, reg, htf = f["atr"].to_numpy(), f["regime"].to_numpy(), f["htf_bias"].to_numpy()
    mins = bar_minutes(f)
    trs = [trama(C, int(n)) for n in q["trama_lens"]]
    ho, hh, hl, hc = heikin(O, H, L, C)
    body, rng = np.abs(hc - ho), hh - hl
    doji = (rng > 0) & (body <= q["doji_body_pct"] * rng)
    bear = (hc < ho).astype(int)
    prior = pd.Series(bear).shift(1).rolling(int(q["prior_len"])).sum().to_numpy() >= q["prior_min"]
    sig = np.where(doji & prior & (mins >= hm(q["start_et"])) & (mins < hm(q["end_et"])))[0]
    out: list[Setup] = []
    for i in sig:
        entry, stop = hh[i] + q["entry_ticks"] * tk, hl[i] - q["stop_ticks"] * tk
        cands = [x[i] for x in trs if x[i] > entry + tk]
        if not cands:
            continue
        tgt = float(min(cands))
        out.append(Setup(NAME, 1, int(i), f.index[i], float(entry), float(stop), float(A[i]), str(reg[i]),
                         float(htf[i]), mm_target=tgt,
                         info={"order": "stop", "tgt_px": tgt, "rr_orig": float((tgt - entry) / (entry - stop))}))
    return out


def detect(df: pd.DataFrame, p: dict) -> list[Setup]:
    return run_both_sides(df, p, _detect_long, with_levels=False)
