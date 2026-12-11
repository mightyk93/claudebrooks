"""Unpack a Databento download into one clean 1-min OHLCV Parquet file (P0).

  python -m brooks.data.unpack data/raw/GLBX-20261211-XXXX.zip

Accepts a Databento batch .zip, a folder, or a single file:
.dbn / .dbn.zst / .csv / .csv.zst / .parquet. Vendor files are never modified;
zips are extracted next to themselves into <name>_unzipped/.

Output: data/processed/mnq_1m.parquet with columns
ts_event (UTC, bar open), open, high, low, close, volume, symbol.
Only a row count and date range are printed (no price stats, so nothing is
summarised about the holdout period).
"""
from __future__ import annotations

import argparse
import io
import zipfile
from pathlib import Path

import pandas as pd

from brooks.config import ROOT

OUT = ROOT / "data" / "processed" / "mnq_1m.parquet"
DATA_SUFFIXES = (".dbn", ".dbn.zst", ".csv", ".csv.zst", ".parquet")
FIXED_PX_SCALE = 1e-9  # Databento fixed-point prices: 1 unit = 1e-9


def _suffix(p: Path) -> str:
    n = p.name.lower()
    return next((s for s in sorted(DATA_SUFFIXES, key=len, reverse=True) if n.endswith(s)), "")


def find_data_files(src: Path) -> list[Path]:
    src = Path(src)
    if src.is_file() and src.suffix.lower() == ".zip":
        dest = src.with_name(src.stem + "_unzipped")
        if not dest.exists():
            with zipfile.ZipFile(src) as z:
                for m in z.namelist():  # guard against path traversal
                    if Path(m).is_absolute() or ".." in Path(m).parts:
                        raise ValueError(f"Unsafe path in zip: {m}")
                z.extractall(dest)
        src = dest
    if src.is_file():
        return [src] if _suffix(src) else []
    return sorted(p for p in src.rglob("*") if p.is_file() and _suffix(p))


def _read_one(p: Path) -> pd.DataFrame:
    s = _suffix(p)
    if s in (".dbn", ".dbn.zst"):
        import databento as db
        store = db.DBNStore.from_file(p)
        df = store.to_df(price_type="float", pretty_ts=True, map_symbols=True).reset_index()
    elif s == ".csv.zst":
        import zstandard
        with open(p, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read()
        df = pd.read_csv(io.BytesIO(raw))
    elif s == ".csv":
        df = pd.read_csv(p)
    else:
        df = pd.read_parquet(p).reset_index()
    return df


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    if "rtype" in df.columns:  # 33 = OHLCV-1m
        df = df[df["rtype"] == 33]
    ts = df["ts_event"]
    ts = pd.to_datetime(ts, unit="ns", utc=True) if pd.api.types.is_integer_dtype(ts) else pd.to_datetime(ts, utc=True)
    out = pd.DataFrame({"ts_event": ts})
    px = df[["open", "high", "low", "close"]].astype(float)
    if px["close"].median() > 1e6:  # fixed-point integers (pretty_px off)
        px = px * FIXED_PX_SCALE
    for c in px.columns:
        out[c] = px[c].values
    out["volume"] = df["volume"].astype(float).values if "volume" in df.columns else 0.0
    out["symbol"] = df["symbol"].astype(str).values if "symbol" in df.columns else ""
    return out


def unpack(src: Path, out: Path = OUT) -> pd.DataFrame:
    files = find_data_files(src)
    if not files:
        raise FileNotFoundError(f"No Databento data files found in {src}")
    df = pd.concat([normalize(_read_one(f)) for f in files], ignore_index=True)
    df = df.sort_values("ts_event").drop_duplicates("ts_event", keep="last").reset_index(drop=True)
    bad = (df["high"] < df[["open", "close"]].max(axis=1)) | (df["low"] > df[["open", "close"]].min(axis=1))
    if bad.any():
        raise ValueError(f"{int(bad.sum())} bars have high/low inconsistent with open/close")
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="Databento .zip, folder or data file")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    df = unpack(Path(a.src), Path(a.out))
    print(f"Wrote {a.out}: {len(df):,} bars, {df['ts_event'].iloc[0]} -> {df['ts_event'].iloc[-1]}, "
          f"symbols: {sorted(df['symbol'].unique())[:5]}")


if __name__ == "__main__":
    main()
