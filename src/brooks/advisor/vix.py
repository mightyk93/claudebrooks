"""VIX confirmation for the MNQ weekly bias (advisory). Spec: docs/mnq_weekly_bias.md section 8.

Data: daily VIX close (VIXCLS) from ALFRED, the St. Louis Fed's archive of values as
published. Point-in-time rule: at time `now` only closes dated before now's New York
date are used, so a session never sees its own day's close.

State (thresholds in rules/params.yaml -> bias.vix):
  RISK_OFF  close >= risk_off_level, or close >= MA x (1 + spike)
  RISK_ON   close <  risk_on_level and close <= MA x (1 + calm)
  NEUTRAL   otherwise
Confirmation of the bias label: BULLISH+RISK_ON or BEARISH+RISK_OFF = CONFIRMED,
BULLISH+RISK_OFF or BEARISH+RISK_ON = CONFLICT, anything else = UNCONFIRMED.
CONFLICT caps the advisory multiplier at conflict_multiplier_cap; nothing ever raises it.
"""
from __future__ import annotations

import csv
import io
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from brooks.config import ROOT

URL = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=VIXCLS"
CACHE = ROOT / "data" / "raw" / "vixcls_alfred.csv"   # gitignored market data
ET = ZoneInfo("America/New_York")


def parse_csv(text: str) -> list[tuple[date, float]]:
    out = []
    rows = csv.reader(io.StringIO(text))
    next(rows, None)
    for r in rows:
        if len(r) < 2 or r[1] in ("", "."):
            continue  # FRED marks holidays with "."
        try:
            out.append((date.fromisoformat(r[0]), float(r[1])))
        except ValueError:
            continue
    return out


def fetch(cache: Path = CACHE) -> list[tuple[date, float]]:
    req = urllib.request.Request(URL)  # default Python UA; the FRED CDN drops some custom UAs
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text)
    return parse_csv(text)


def load(offline: bool = False, cache: Path = CACHE) -> list[tuple[date, float]]:
    if not offline:
        try:
            return fetch(cache)
        except Exception:
            pass  # fall back to the last cached copy
    return parse_csv(cache.read_text()) if cache.exists() else []


def vix_state(series: list[tuple[date, float]], now: datetime, vp: dict) -> dict | None:
    today = now.astimezone(ET).date()
    known = [v for d, v in series if d < today]
    n = vp["ma_days"]
    if len(known) < n:
        return None
    close, ma = known[-1], sum(known[-n:]) / n
    last_date = max(d for d, _ in series if d < today)
    if close >= vp["risk_off_level"] or close >= ma * (1 + vp["spike"]):
        state = "RISK_OFF"
    elif close < vp["risk_on_level"] and close <= ma * (1 + vp["calm"]):
        state = "RISK_ON"
    else:
        state = "NEUTRAL"
    return {"close": close, "date": last_date.isoformat(), "ma": round(ma, 2),
            "vs_ma": round(close / ma - 1, 3), "state": state}


def confirm(label: str, state: str | None) -> str:
    if state is None:
        return "NO_DATA"
    if (label, state) in (("BULLISH", "RISK_ON"), ("BEARISH", "RISK_OFF")):
        return "CONFIRMED"
    if (label, state) in (("BULLISH", "RISK_OFF"), ("BEARISH", "RISK_ON")):
        return "CONFLICT"
    return "UNCONFIRMED"
