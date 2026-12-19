import copy

import numpy as np
import pandas as pd
import pytest

from brooks.backtest import pipeline as pl
from brooks.backtest.report import render_html


def _raw_1m(n_days=25, seed=3):
    rng = np.random.default_rng(seed)
    idx = []
    d0 = pd.Timestamp("2024-03-04", tz="America/New_York")
    for d in range(n_days):
        day = d0 + pd.Timedelta(days=d)
        if day.weekday() >= 5:
            continue
        idx.extend(pd.date_range(day + pd.Timedelta(hours=9, minutes=30), day + pd.Timedelta(hours=15, minutes=59), freq="1min"))
    idx = pd.DatetimeIndex(idx).tz_convert("UTC")
    c = 18000 + np.cumsum(rng.normal(0, 2.5, len(idx)))
    o = np.r_[c[0], c[:-1]]
    q = lambda x: np.round(x * 4) / 4
    return pd.DataFrame({"open": q(o), "high": q(np.maximum(o, c) + abs(rng.normal(0, 1, len(idx)))),
                         "low": q(np.minimum(o, c) - abs(rng.normal(0, 1, len(idx)))), "close": q(c), "volume": 10.0}, index=idx)


@pytest.fixture(scope="module")
def small_params(params):
    q = copy.deepcopy(params)
    q["random_baseline"]["signal_prob"] = 0.5
    q["monte_carlo"]["paths"] = 50
    return q


def test_run_split_and_report(small_params):
    news = pd.DataFrame({"ts": pd.DatetimeIndex([], tz="UTC"), "event": []})
    r = pl.run_split("in_sample", small_params, raw=_raw_1m(), news=news, early={})
    s = r["strategies"]["RANDOM_BASELINE"]
    assert s["is_baseline"] and s["variants"]["fixed"]["base"]["n"] > 0
    assert set(s["variants"]) == {"fixed", "scale"} and set(s["mc"]) == {"normal", "recovery"}
    assert "hold_min_avg" in s["variants"]["fixed"]["base"] and s["monthly"]
    rep = {"meta": pl._meta(small_params, "in_sample"), "splits": {"in_sample": r}}
    rep["gate"] = pl.gate("validation", {"in_sample": r, "validation": r}, small_params)
    assert "RANDOM_BASELINE" not in rep["gate"]["candidates"]   # the baseline is never a candidate
    assert rep["gate"]["status"] in ("no_candidate", "pass", "fail")
    assert "btRender" in render_html(rep)


def test_holdout_locked_unless_frozen(params):
    with pytest.raises(PermissionError):
        pl.run_split("holdout", params)
    with pytest.raises(PermissionError):
        pl.run_holdout(params)


def test_gate_logic(small_params):
    cand = lambda exp, n, mc: {"is_baseline": False, "variants": {"fixed": {
        "base": {"n": n, "exp_R": exp, "max_dd_usd": -500}, "drop_top2": {"exp_R": exp - 0.02}, "stress": {"exp_R": exp - 0.03}}},
        "mc": {"normal": {"pass": mc}}}
    base = {"is_baseline": True, "variants": {}, "mc": {"normal": {"pass": 0.30}}}
    val = {"strategies": {"X": cand(0.05, 80, 0.40), "B": base}}
    ins = {"strategies": {"X": cand(0.02, 300, 0.4)}}
    g = pl.gate("validation", {"in_sample": ins, "validation": val}, small_params)
    assert g["status"] == "pass" and g["passed"] == ["X"]
    val["strategies"]["X"] = cand(0.05, 74, 0.40)            # 74 < 75 trades
    assert pl.gate("validation", {"in_sample": ins, "validation": val}, small_params)["status"] == "fail"
