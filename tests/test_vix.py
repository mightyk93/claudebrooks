from datetime import date, datetime, timedelta, timezone

from brooks.advisor.vix import confirm, parse_csv, vix_state
from brooks.config import load_params

VP = load_params()["bias"]["vix"]


def series(vals, end=date(2026, 12, 17)):
    return [(end - timedelta(days=len(vals) - 1 - i), v) for i, v in enumerate(vals)]


def test_parse_skips_holiday_dots():
    s = parse_csv("observation_date,VIXCLS\n2026-12-24,14.1\n2026-12-25,.\n2026-12-26,15\n")
    assert s == [(date(2026, 12, 24), 14.1), (date(2026, 12, 26), 15.0)]


def test_states():
    now = datetime(2026, 12, 18, 14, tzinfo=timezone.utc)
    assert vix_state(series([15] * 19 + [26]), now, VP)["state"] == "RISK_OFF"        # level
    assert vix_state(series([15] * 19 + [18]), now, VP)["state"] == "RISK_OFF"        # spike vs MA
    assert vix_state(series([18] * 19 + [16]), now, VP)["state"] == "RISK_ON"
    assert vix_state(series([18] * 20), now, VP)["state"] == "NEUTRAL"
    assert vix_state(series([18] * 5), now, VP) is None


def test_no_same_day_close():
    now = datetime(2026, 12, 17, 20, tzinfo=timezone.utc)   # 15:00 ET on the 17th
    st = vix_state(series([15] * 20 + [40]), now, VP)       # the 40 is dated the 17th
    assert st["close"] == 15 and st["date"] == "2026-12-16"


def test_confirmation():
    assert confirm("BULLISH", "RISK_ON") == "CONFIRMED"
    assert confirm("BEARISH", "RISK_OFF") == "CONFIRMED"
    assert confirm("BULLISH", "RISK_OFF") == "CONFLICT"
    assert confirm("NEUTRAL", "RISK_OFF") == "UNCONFIRMED"
    assert confirm("BULLISH", None) == "NO_DATA"
