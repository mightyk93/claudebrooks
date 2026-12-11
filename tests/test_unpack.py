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
