"""Replay day builder: holdout cut-off, RTH window, raw (unadjusted) prices, tick packing round-trip."""
from datetime import date

import numpy as np
import pandas as pd

from brooks.data import replay


def _session(day: str, base: float, roll_adj: float = 0.0, minutes=range(390)) -> pd.DataFrame:
    t0 = pd.Timestamp(f"{day} 09:30", tz="America/New_York")
    rows = []
    for m in minutes:
        o = base + m * 0.25
        rows.append(dict(ts_event=(t0 + pd.Timedelta(minutes=m)).tz_convert("UTC"), open=o + roll_adj, high=o + 1 + roll_adj,
                         low=o - 0.5 + roll_adj, close=o + 0.25 + roll_adj, volume=10 + m, roll_adj=roll_adj))
    pre = t0 - pd.Timedelta(minutes=5)  # a pre-market bar that must be ignored
    rows.append(dict(ts_event=pre.tz_convert("UTC"), open=1, high=1, low=1, close=1, volume=1, roll_adj=roll_adj))
    return pd.DataFrame(rows)


def unpack(p: int, b: list[int]) -> np.ndarray:
    r = np.array(b).reshape(390, 5)
    out, pc = [], p
    for d_o, dh, dl, dc, v in r:
        o = pc + d_o
        out.append([o * 0.25, (o + dh) * 0.25, (o - dl) * 0.25, (o + dc) * 0.25, v])
        pc = o + dc
    return np.array(out)


def test_holdout_dates_dropped_and_raw_prices():
    df = pd.concat([_session("2026-06-30", 20000, roll_adj=100), _session("2026-07-01", 21000)])
    days = replay.rth_days(df, cutoff=date(2026, 7, 1))
    assert list(days) == [date(2026, 6, 30)]
    a = days[date(2026, 6, 30)]
    assert a.shape == (390, 5)
    assert a[0, 0] == 20000 and a[389, 3] == 20000 + 389 * 0.25 + 0.25  # roll_adj removed


def test_short_sessions_skipped_and_gaps_filled():
    half = _session("2025-11-28", 20000, minutes=range(210))
    gap = _session("2025-12-01", 20000, minutes=[m for m in range(390) if m != 100])
    days = replay.rth_days(pd.concat([half, gap]), cutoff=date(2026, 7, 1))
    assert list(days) == [date(2025, 12, 1)]
    a = days[date(2025, 12, 1)]
    assert (a[100, :4] == a[99, 3]).all() and a[100, 4] == 0


def test_pack_round_trip():
    a = replay.rth_days(_session("2024-03-04", 18000.5), cutoff=date(2026, 7, 1))[date(2024, 3, 4)]
    p, b = replay.pack(a)
    assert len(b) == 390 * 5
    assert np.allclose(unpack(p, b), a)


def test_build_never_reads_holdout(monkeypatch, tmp_path):
    seen = []
    real = pd.read_parquet
    monkeypatch.setattr(pd, "read_parquet", lambda path, *a, **k: seen.append(str(path)) or _session("2024-03-04", 18000))
    monkeypatch.setattr(replay, "source_info", lambda: {})
    info = replay.build(tmp_path)
    assert all("holdout" not in s for s in seen) and len(seen) == 2
    assert info["n_days"] == 1 and (tmp_path / "mnq_rth_2024.json").exists()
    monkeypatch.setattr(pd, "read_parquet", real)
