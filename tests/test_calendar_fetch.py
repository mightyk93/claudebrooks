from datetime import datetime, timezone

from brooks.data.calendar_fetch import to_doc


def test_to_doc_keeps_usd_and_converts_to_et():
    payload = {"events": [
        {"ts": 1760702400, "currency": "EUR", "impact": "high", "title": "ECB"},
        {"ts": 1760704200, "currency": "USD", "impact": "high", "title": "Building Permits MoM",
         "forecast": "1.33M", "previous": "1.31M", "actual": "", "period": "2026-09"},
        {"ts": 1766534400, "currency": "USD", "impact": "holiday", "title": "Christmas"},
    ]}
    d = to_doc(payload, now=datetime(2026, 10, 17, 12, 0, tzinfo=timezone.utc))
    assert [e["event"] for e in d["events"]] == ["Building Permits MoM", "Christmas"]
    bp = d["events"][0]
    assert (bp["date"], bp["time_et"], bp["impact"]) == ("2025-10-17", "08:30", "high")
    assert d["events"][1]["time_et"] == ""
    assert d["read_at"] == "2026-10-17 08:00 ET" and d["source"] == "showmytrades"


def test_vix_block_shape_and_failure(monkeypatch):
    from datetime import date
    from brooks.advisor import vix
    from brooks.data import calendar_fetch as cf
    monkeypatch.setattr(vix, "load", lambda offline=False: [(date(2026, 11, 1 + i), 18.0) for i in range(25)])
    b = cf.vix_block(datetime(2026, 12, 18, 14, tzinfo=timezone.utc))
    assert b["vix"]["state"] == "NEUTRAL" and b["vix"]["close"] == 18.0
    monkeypatch.setattr(vix, "load", lambda offline=False: [])
    assert cf.vix_block() == {}
