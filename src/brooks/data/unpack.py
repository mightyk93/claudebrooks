"""Unpack a Databento download into one clean 1-min OHLCV Parquet file (P0).

  python -m brooks.data.unpack data/raw/GLBX-20261211-XXXX.zip

Accepts a Databento batch .zip, a folder, or a single file:
.dbn / .dbn.zst / .csv / .csv.zst / .parquet. Vendor files are never modified;
zips are extracted next to themselves into <name>_unzipped/.

If the download holds many contracts (stype "parent", e.g. MNQ.FUT), spreads
are dropped and a continuous front-month series is built:
- front month for trading day d = outright with the most volume on day d-1
  (no look-ahead), and the series never rolls back to an earlier expiry;
- difference back-adjustment: at each roll, all earlier bars are shifted by
  (new contract close - old contract close) at the last minute both traded.
  Column roll_adj holds the shift, so raw price = adjusted price - roll_adj.

Output is written straight into data/in_sample, data/validation and
data/holdout (split by trading date, see params.yaml data_split), so no file
mixes holdout with development data. Only in-sample and validation details
are printed; the holdout file is written and not summarised (CLAUDE.md rule 3).
"""
from __future__ import annotations

import argparse
import io
import zipfile
from pathlib import Path

import pandas as pd

from brooks.config import ROOT

OUT_NAME = "mnq_1m.parquet"
ET = "America/New_York"
MONTHS = {"F": 1, "G": 2, "H": 3, "J": 4, "K": 5, "M": 6, "N": 7, "Q": 8, "U": 9, "V": 10, "X": 11, "Z": 12}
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


def trading_date(ts: pd.Series) -> pd.Series:
    return (ts.dt.tz_convert(ET) + pd.Timedelta(hours=6)).dt.date


def expiry_key(symbol: str, ref_year: int) -> tuple[int, int]:
    """'MNQZ6' -> (2026, 12), picking the decade closest to ref_year (never > 1 year back)."""
    code, digit = symbol[-2], int(symbol[-1])
    year = ref_year - (ref_year % 10) + digit
    if year - 10 >= ref_year - 1:
        year -= 10
    elif year < ref_year - 1:
        year += 10
    return year, MONTHS[code]


def build_continuous(df: pd.DataFrame) -> pd.DataFrame:
    outr = df[~df["symbol"].str.contains("-")].copy()           # drop calendar spreads
    outr["td"] = trading_date(outr["ts_event"])
    vol = outr.groupby(["td", "symbol"])["volume"].sum().unstack(fill_value=0.0).sort_index()
    days = list(vol.index)
    front: dict = {}
    cur = None
    for i in range(1, len(days)):
        cand = vol.loc[days[i - 1]].idxmax()
        ref = days[i].year
        if cur is None or expiry_key(cand, ref) > expiry_key(cur, ref):
            cur = cand
        front[days[i]] = cur
    cont = outr[outr["td"].map(front).eq(outr["symbol"])]       # first day has no prior volume: dropped
    cont = cont.sort_values("ts_event").reset_index(drop=True)
    cont["roll_adj"] = 0.0
    sym = cont["symbol"].to_numpy()
    for r in reversed([i for i in range(1, len(cont)) if sym[i] != sym[i - 1]]):
        old, new, t_roll = sym[r - 1], sym[r], cont["ts_event"].iat[r]
        win = outr[(outr["ts_event"] < t_roll) & (outr["ts_event"] >= t_roll - pd.Timedelta(days=4))
                   & outr["symbol"].isin([old, new])]
        piv = win.pivot_table(index="ts_event", columns="symbol", values="close").dropna()
        if len(piv) and old in piv and new in piv:
            gap = float(piv[new].iloc[-1] - piv[old].iloc[-1])
        else:
            gap = float(cont["open"].iat[r] - cont["close"].iat[r - 1])
        cont.loc[: r - 1, "roll_adj"] += gap
    for c in ("open", "high", "low", "close"):
        cont[c] = cont[c] + cont["roll_adj"]
    return cont.drop(columns="td")


def unpack(src: Path, out: Path | None = None) -> pd.DataFrame:
    files = find_data_files(src)
    if not files:
        raise FileNotFoundError(f"No Databento data files found in {src}")
    df = pd.concat([normalize(_read_one(f)) for f in files], ignore_index=True)
    if df["symbol"].nunique() > 1:
        df = build_continuous(df)
    else:
        df["roll_adj"] = 0.0
    df = df.sort_values("ts_event").drop_duplicates("ts_event", keep="last").reset_index(drop=True)
    bad = (df["high"] < df[["open", "close"]].max(axis=1)) | (df["low"] > df[["open", "close"]].min(axis=1))
    if bad.any():
        raise ValueError(f"{int(bad.sum())} bars have high/low inconsistent with open/close")
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(out, index=False)
    return df


def split_and_write(df: pd.DataFrame, splits: dict, root: Path = ROOT / "data") -> dict:
    td = trading_date(df["ts_event"])
    info = {}
    for name, (a, b) in splits.items():
        part = df[(td >= pd.Timestamp(a).date()) & (td <= pd.Timestamp(b).date())]
        dest = root / name / OUT_NAME
        dest.parent.mkdir(parents=True, exist_ok=True)
        part.to_parquet(dest, index=False)
        if name == "holdout":
            info[name] = {"file": str(dest)}                     # not summarised (rule 3)
            continue
        sym = part["symbol"].to_numpy()
        rolls = [(str(part["ts_event"].iat[i].date()), sym[i - 1], sym[i])
                 for i in range(1, len(part)) if sym[i] != sym[i - 1]]
        info[name] = {"file": str(dest), "bars": len(part), "first": str(part["ts_event"].iat[0]),
                      "last": str(part["ts_event"].iat[-1]), "rolls": rolls}
    return info


def main(argv=None):
    from brooks.config import load_params
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="Databento .zip, folder or data file")
    a = ap.parse_args(argv)
    df = unpack(Path(a.src))
    info = split_and_write(df, load_params()["data_split"])
    for name, d in info.items():
        print(name, {k: v for k, v in d.items() if k != "rolls"})
        for r in d.get("rolls", []):
            print("   roll", *r)


if __name__ == "__main__":
    main()
