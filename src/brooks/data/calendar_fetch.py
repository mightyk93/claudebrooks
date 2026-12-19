"""Fetch USD economic-calendar events from the ShowMyTrades public API.

Prints the cockpit calendar document as JSON:
  {"events": [{date, time_et, event, impact, period, forecast, previous, actual}],
   "read_at": "YYYY-MM-DD HH:MM ET", "source": "showmytrades",
   "vix": {close, date, ma, vs_ma, state} or omitted}   (VIX: ALFRED prior close, brooks.advisor.vix)

No API key is needed. Usage: python -m brooks.data.calendar_fetch [--days 7]
The output is data for the cockpit's session plan, not trading rules.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

URL = "https://showmytrades.com/api/public/calendar/v1"
ET = ZoneInfo("America/New_York")


def to_doc(payload: dict, now: datetime | None = None) -> dict:
    events = []
    for e in payload.get("events", []):
        if e.get("currency") != "USD":
            continue
        t = datetime.fromtimestamp(int(e["ts"]), timezone.utc).astimezone(ET)
        holiday = e.get("impact") == "holiday"
        events.append({
            "date": t.strftime("%Y-%m-%d"),
            "time_et": "" if holiday else t.strftime("%H:%M"),
            "event": str(e.get("title", "")).strip()[:120],
            "impact": e.get("impact", ""),
            "period": str(e.get("period", ""))[:30],
            "forecast": str(e.get("forecast", ""))[:30],
            "previous": str(e.get("previous", ""))[:30],
            "actual": str(e.get("actual", ""))[:30],
        })
    events.sort(key=lambda x: (x["date"], x["time_et"]))
    now = (now or datetime.now(timezone.utc)).astimezone(ET)
    return {"events": events[:300], "read_at": now.strftime("%Y-%m-%d %H:%M ET"),
            "source": "showmytrades"}


def fetch(days: int = 7) -> dict:
    q = f"{URL}?currency=USD&impact=high,medium,holiday&days={days}"
    req = urllib.request.Request(q, headers={"User-Agent": "orb-cockpit/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def vix_block(now: datetime | None = None) -> dict:
    """{"vix": {...}} for the cockpit sidebar, or {} if ALFRED is unreachable and nothing is cached."""
    try:
        from brooks.advisor import vix
        from brooks.config import load_params
        st = vix.vix_state(vix.load(), now or datetime.now(timezone.utc), load_params()["bias"]["vix"])
        return {"vix": st} if st else {}
    except Exception:
        return {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--no-vix", action="store_true", help="leave out the VIX block")
    a = ap.parse_args(argv)
    doc = to_doc(fetch(a.days))
    if not a.no_vix:
        doc.update(vix_block())
    json.dump(doc, sys.stdout, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
