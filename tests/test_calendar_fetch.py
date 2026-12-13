from datetime import datetime, timezone

from brooks.paper.calendar_fetch import to_doc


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
