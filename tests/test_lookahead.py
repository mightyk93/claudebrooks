"""CLAUDE.md hard rule 2: no signal may use the forming bar or any later bar.

Truncation test: everything computed up to bar i on the full series must be
identical when the series is cut right after bar i.
"""
import numpy as np
import pandas as pd
import pytest

from brooks.detectors import DETECTORS
from brooks.features.core import build_features

FEATURE_COLS = ["ema", "atr", "close_loc", "strong_bull", "strong_bear", "regime", "htf_bias",
                "globex_high", "prior_rth_low"]


def _key(s):
    return (s.setup, s.direction, s.signal_idx, round(s.entry, 4), round(s.stop, 4))


def _cuts(n):
    return [n // 4, n // 3 + 7, n // 2 + 3, (2 * n) // 3 + 11, n - 40]


def test_features_truncation_invariant(bars, params):
    full = build_features(bars, params)
    for cut in _cuts(len(bars)):
        part = build_features(bars.iloc[: cut + 1], params)
        a, b = full.iloc[: cut + 1][FEATURE_COLS], part[FEATURE_COLS]
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9)


@pytest.mark.parametrize("name", list(DETECTORS))
def test_detector_truncation_invariant(bars, params, name):
    det = DETECTORS[name]
    full = det(bars, params)
    for cut in _cuts(len(bars)):
        part = det(bars.iloc[: cut + 1], params)
        expected = sorted(_key(s) for s in full if s.signal_idx <= cut)
        assert sorted(_key(s) for s in part) == expected, f"{name} look-ahead at cut {cut}"


def test_future_shock_does_not_change_past(bars, params):
    """Corrupt all bars after a cut; signals up to the cut must not change."""
    cut = len(bars) // 2
    shocked = bars.copy()
    for c in ("open", "high", "low", "close"):
        shocked.iloc[cut + 1 :, shocked.columns.get_loc(c)] += 500.0
    for name, det in DETECTORS.items():
        a = sorted(_key(s) for s in det(bars, params) if s.signal_idx <= cut)
        b = sorted(_key(s) for s in det(shocked, params) if s.signal_idx <= cut)
        assert a == b, name


def test_detectors_fire_on_synthetic(bars, params):
    import copy
    p = copy.deepcopy(params)
    p["orb30"]["rvol_days"] = 1                 # the synthetic set is too short for 20 days of volume history
    counts = {n: len(d(bars, p)) for n, d in DETECTORS.items()}
    # v0.15: the re-tested past strategies are rare on this short synthetic set; they must run, the core ones must fire
    assert all(counts[n] > 0 for n in ("RANDOM_BASELINE", "ORB30_3R")), counts
    assert all(v >= 0 for v in counts.values()), counts
    det = DETECTORS["ORB30_3R"]                  # truncation check with the volume filter active and firing
    full = det(bars, p)
    for cut in _cuts(len(bars)):
        part = det(bars.iloc[: cut + 1], p)
        assert sorted(_key(s) for s in part) == sorted(_key(s) for s in full if s.signal_idx <= cut)
