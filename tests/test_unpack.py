import io
import json
import zipfile

import pandas as pd
import zstandard

from brooks.data.unpack import unpack


def _databento_csv(fixed_point: bool) -> bytes:
    ts = pd.date_range("2024-03-05 14:30", periods=3, freq="1min", tz="UTC")
    scale = 1e9 if fixed_point else 1.0
    px = lambda v: [int(x * scale) if fixed_point else x for x in v]
    df = pd.DataFrame({
        "ts_event": ts.astype("int64") if fixed_point else ts.strftime("%Y-%m-%dT%H:%M:%S.000000000Z"),
        "rtype": 33, "publisher_id": 1, "instrument_id": 42,
        "open": px([18000.0, 18001.0, 18002.0]), "high": px([18001.5, 18002.5, 18003.0]),
        "low": px([17999.0, 18000.25, 18001.0]), "close": px([18001.0, 18002.0, 18002.5]),
        "volume": [10, 20, 30], "symbol": "MNQ.v.0",
    })
    return df.to_csv(index=False).encode()


def test_unpack_zip_with_zst_csv(tmp_path):
    z = tmp_path / "GLBX-test.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("glbx-mdp3.ohlcv-1m.csv.zst", zstandard.ZstdCompressor().compress(_databento_csv(True)))
        zf.writestr("metadata.json", json.dumps({"schema": "ohlcv-1m"}))
    out = tmp_path / "out.parquet"
    df = unpack(z, out)
    assert len(df) == 3 and out.exists()
    assert df["close"].tolist() == [18001.0, 18002.0, 18002.5]   # fixed-point scaled
    assert str(df["ts_event"].dt.tz) == "UTC"
    assert (tmp_path / "GLBX-test_unzipped").is_dir()             # zip itself untouched


def test_unpack_plain_csv_pretty(tmp_path):
    f = tmp_path / "data.csv"
    f.write_bytes(_databento_csv(False))
    df = unpack(f, tmp_path / "out.parquet")
    assert df["open"].iloc[0] == 18000.0
    assert df["ts_event"].iloc[0] == pd.Timestamp("2024-03-05 14:30", tz="UTC")


def test_continuous_roll_prev_day_volume_and_back_adjust(tmp_path):
    from brooks.data.unpack import build_continuous, normalize
    rows = []
    # 3 trading days (18:00 ET start = 23:00 UTC in March pre-DST), 2 bars/day per contract
    for d, (vol_old, vol_new) in enumerate([(100, 10), (10, 100), (5, 200)]):
        base = pd.Timestamp("2024-03-04 15:00", tz="UTC") + pd.Timedelta(days=d)
        for k in range(2):
            t = base + pd.Timedelta(minutes=k)
            rows.append([t, 18000.0 + d, "MNQH4", vol_old])
            rows.append([t, 18100.0 + d, "MNQM4", vol_new])          # +100 basis
            rows.append([t, -100.0, "MNQH4-MNQM4", 1])
    df = pd.DataFrame(rows, columns=["ts_event", "close", "symbol", "volume"])
    for c in ("open", "high", "low"):
        df[c] = df["close"]
    cont = build_continuous(normalize(df))
    # day 0 dropped (no prior volume); day 1 uses day-0 leader H4; day 2 uses day-1 leader M4
    assert cont["symbol"].tolist() == ["MNQH4", "MNQH4", "MNQM4", "MNQM4"]
    assert not cont["symbol"].str.contains("-").any()
    # pre-roll bars shifted by +100 so the series is continuous at the roll
    assert cont["roll_adj"].tolist() == [100.0, 100.0, 0.0, 0.0]
    assert cont["close"].tolist() == [18101.0, 18101.0, 18102.0, 18102.0]


def test_expiry_key_decade():
    from brooks.data.unpack import expiry_key
    assert expiry_key("MNQZ6", 2026) == (2026, 12)
    assert expiry_key("MNQH7", 2026) == (2027, 3)
    assert expiry_key("MNQH1", 2030) == (2031, 3)
    assert expiry_key("MNQZ9", 2030) == (2029, 12)
