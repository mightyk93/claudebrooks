"""Event calendars: CME equity-futures early closes and news blackout events.

Early closes (ET, last bar = close - 1 min):
- 13:00 on MLK, Presidents, Memorial, Juneteenth, Independence Day (observed),
  Labor Day, Thanksgiving;
- 13:15 on the day after Thanksgiving, July 3 (weekday, when July 4 is a
  Tue-Fri) and Dec 24 (weekday, when Dec 25 is not Saturday... see below).
Rule output was checked against the in-sample + validation data, where the
observed list also has one-off closes (Good Friday with NFP, national days of
mourning). Always re-check against CME's holiday calendar before live use.
"""
from __future__ import annotations

from datetime import date, time, timedelta
from pathlib import Path

import pandas as pd

from brooks.config import ROOT

EARLY_CLOSE_CSV = ROOT / "config" / "cme_early_close.csv"
NEWS_CSV = ROOT / "config" / "news_calendar.csv"


def _nth_weekday(y: int, m: int, wd: int, n: int) -> date:
    d = date(y, m, 1)
    d += timedelta(days=(wd - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(y: int, m: int, wd: int) -> date:
    d = date(y, m + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - wd) % 7)


def _observed(d: date) -> date:
    return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d


def early_closes_by_rule(year: int) -> dict[date, time]:
    one, quarter = time(13, 0), time(13, 15)
    out = {
        _nth_weekday(year, 1, 0, 3): one,          # MLK
        _nth_weekday(year, 2, 0, 3): one,          # Presidents
        _last_weekday(year, 5, 0): one,            # Memorial
        _nth_weekday(year, 9, 0, 1): one,          # Labor
        _observed(date(year, 7, 4)): one,          # Independence Day
    }
    if year >= 2022:
        out[_observed(date(year, 6, 19))] = one    # Juneteenth
    tg = _nth_weekday(year, 11, 3, 4)
    out[tg] = one
    out[tg + timedelta(days=1)] = quarter          # Black Friday
    j3 = date(year, 7, 3)
    if j3.weekday() < 5 and date(year, 7, 4).weekday() not in (5, 6, 0):
        out[j3] = quarter
    d24 = date(year, 12, 24)
    if d24.weekday() < 4 or (d24.weekday() == 4 and date(year, 12, 25).weekday() != 5):
        if date(year, 12, 25).weekday() not in (5, 6):
            out[d24] = quarter
    return out


def load_early_closes(path: Path = EARLY_CLOSE_CSV) -> dict[date, time]:
    df = pd.read_csv(path)
    return {pd.Timestamp(d).date(): pd.Timestamp(t).time() for d, t in zip(df["date"], df["close_et"])}


def load_news(path: Path = NEWS_CSV) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df
