"""Real-data replay days for the ORB Cockpit's Random replay.

  python -m brooks.data.replay build     # data/in_sample + data/validation -> data/replay/*.json
  python -m brooks.data.replay sync      # check the shared Drive folder; re-download, unpack, build if changed

Source: the Databento GLBX.MDP3 ohlcv-1m MNQ.FUT batch in the user's Drive folder
(DRIVE_FOLDER), unpacked by brooks.data.unpack into a continuous front-month series.
Replay prices are the traded contract's own prices (adjusted price - roll_adj), not
back-adjusted.

Holdout (CLAUDE.md rule 3): only data/in_sample and data/validation are read, and any
session dated on or after params data_split.holdout[0] is dropped. data/holdout is
never opened.

Output (gitignored, like all market data): data/replay/index.json and one file per year,
mnq_rth_<year>.json. Each day holds 390 one-minute RTH bars (09:30-15:59 ET) packed as
ticks: per bar [open - previous close, high - open, open - low, close - open, volume],
with the first bar's "previous close" = the day's base price p (ticks). Early-close days
and days missing more than MAX_GAP minutes are skipped; single missing minutes are
filled with a flat bar at the previous close (volume 0).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from brooks.config import ROOT

ET = "America/New_York"
TICK = 0.25
MAX_GAP = 10
OUT = ROOT / "data" / "replay"
RAW = ROOT / "data" / "raw"
DRIVE_FOLDER = "1AjK13HmsADb6Z8EhnGyyVfrc7yDo49-t"


def holdout_start() -> date:
    p = yaml.safe_load((ROOT / "rules" / "params.yaml").read_text())
    return date.fromisoformat(p["data_split"]["holdout"][0])


def rth_days(df: pd.DataFrame, cutoff: date) -> dict[date, np.ndarray]:
    """{ET date: (390, 5) array of raw-price open/high/low/close/volume} for full RTH sessions."""
    ts = pd.to_datetime(df["ts_event"], utc=True).dt.tz_convert(ET)
    raw = df[["open", "high", "low", "close"]].to_numpy(float) - df["roll_adj"].to_numpy(float)[:, None]
    mins = (ts.dt.hour * 60 + ts.dt.minute).to_numpy() - 570
    keep = (mins >= 0) & (mins < 390)
    d = pd.DataFrame(raw[keep], columns=["o", "h", "l", "c"])
    d["v"] = df["volume"].to_numpy(float)[keep]
    d["m"] = mins[keep]
    d["date"] = ts.dt.date.to_numpy()[keep]
    out = {}
    for day, g in d.groupby("date", sort=True):
        if day >= cutoff or len(g) < 390 - MAX_GAP or g["m"].max() < 385:
            continue
        a = np.full((390, 5), np.nan)
        a[g["m"].to_numpy()] = g[["o", "h", "l", "c", "v"]].to_numpy()
        if np.isnan(a[0, 0]):
            continue
        for i in range(1, 390):  # flat bar at the previous close for a missing minute
            if np.isnan(a[i, 0]):
                a[i, :4] = a[i - 1, 3]
                a[i, 4] = 0
        out[day] = a
    return out


def pack(a: np.ndarray) -> tuple[int, list[int]]:
    t = np.rint(a[:, :4] / TICK).astype(np.int64)
    o, h, l, c = t.T
    prev = np.r_[o[0], c[:-1]]
    rows = np.column_stack([o - prev, h - o, o - l, c - o, np.rint(a[:, 4]).astype(np.int64)])
    assert (rows[:, 1] >= 0).all() and (rows[:, 2] >= 0).all()
    return int(o[0]), rows.ravel().tolist()


def source_info() -> dict:
    mans = sorted(RAW.glob("*/manifest.json"))
    if not mans:
        return {}
    m = json.loads(mans[-1].read_text())
    f = next(x for x in m["files"] if x["filename"].endswith(".ohlcv-1m.csv"))
    return {"job": m["job_id"], "file": f["filename"], "sha256": f["hash"].split(":")[-1]}


def build(out: Path = OUT) -> dict:
    cutoff = holdout_start()
    days: dict[date, np.ndarray] = {}
    for split in ("in_sample", "validation"):  # never data/holdout
        days.update(rth_days(pd.read_parquet(ROOT / "data" / split / "mnq_1m.parquet"), cutoff))
    assert all(d < cutoff for d in days), "holdout session in replay data"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("mnq_rth_*.json"):
        old.unlink()
    years: dict[str, list[str]] = {}
    for y in sorted({d.year for d in days}):
        recs = []
        for d in sorted(x for x in days if x.year == y):
            p, b = pack(days[d])
            recs.append({"d": d.isoformat(), "p": p, "b": b})
        (out / f"mnq_rth_{y}.json").write_text(json.dumps({"v": 1, "year": y, "days": recs}, separators=(",", ":")))
        years[str(y)] = [r["d"] for r in recs]
    idx = {"v": 1, "built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": source_info(), "drive_folder": DRIVE_FOLDER, "last_date": max(days).isoformat(),
           "cutoff_excl": cutoff.isoformat(), "n_days": len(days), "years": years}
    (out / "index.json").write_text(json.dumps(idx, separators=(",", ":")))
    return idx


# ---- sync with the Drive folder -------------------------------------------------------

def _curl(url: str, dest: Path | None = None) -> bytes:
    cmd = ["curl", "-sSL", "--fail", "--retry", "3", url]
    if dest:
        subprocess.run(cmd + ["-o", str(dest)], check=True)
        return b""
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def _dl(file_id: str) -> str:
    return f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"


def drive_listing() -> dict[str, str]:
    html = _curl(f"https://drive.google.com/embeddedfolderview?id={DRIVE_FOLDER}").decode("utf-8", "replace")
    pairs = re.findall(r'file/d/([A-Za-z0-9_-]+).*?flip-entry-title">([^<]+)<', html, flags=re.S)
    return {name.strip(): fid for fid, name in pairs}


def sync() -> int:
    files = drive_listing()
    if "manifest.json" not in files:
        print("Drive folder not readable or has no manifest.json; nothing changed.")
        return 2
    man = json.loads(_curl(_dl(files["manifest.json"])))
    f = next(x for x in man["files"] if x["filename"].endswith(".ohlcv-1m.csv"))
    want = f["hash"].split(":")[-1]
    have = source_info().get("sha256")
    idx = OUT / "index.json"
    built = json.loads(idx.read_text()).get("source", {}).get("sha256") if idx.exists() else None
    if want == have == built:
        print(f"In sync: {man['job_id']} {f['filename']} sha256 {want[:12]}")
        return 0
    if want != have:
        job = RAW / man["job_id"]
        job.mkdir(parents=True, exist_ok=True)
        for name in ("manifest.json", "metadata.json", "condition.json", f["filename"]):
            if name in files:
                _curl(_dl(files[name]), job / name)
        h = hashlib.sha256()
        with open(job / f["filename"], "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != want:
            print("Downloaded CSV does not match the manifest hash; replay data not rebuilt.")
            return 3
        subprocess.run([sys.executable, "-m", "brooks.data.unpack", str(job / f["filename"])], check=True, cwd=ROOT)
    info = build()
    print(f"CHANGED: rebuilt replay from {man['job_id']}: {info['n_days']} days to {info['last_date']}")
    return 10


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "sync"])
    a = ap.parse_args()
    if a.cmd == "build":
        i = build()
        print(f"Built {i['n_days']} replay days, {min(i['years'])}-{i['last_date']} (sessions before {i['cutoff_excl']} only)")
    else:
        sys.exit(sync())
