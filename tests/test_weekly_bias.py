from datetime import datetime, timezone

from brooks.advisor.weekly_bias import catalyst_score, catalysts_from_calendar, compute, news_score
from brooks.config import load_params

BP = load_params()["bias"]
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def test_hot_cpi_is_bearish_and_beat_is_bullish():
    assert catalyst_score({"name": "US CPI m/m", "actual": 0.4, "forecast": 0.3}, BP) < 0
    assert catalyst_score({"name": "ISM Manufacturing PMI", "actual": 52, "forecast": 49}, BP) > 0
    assert catalyst_score({"name": "US CPI", "actual": None, "forecast": 0.3}, BP) is None
    assert catalyst_score({"name": "x", "direction_override": 3}, BP) == 1.0


def test_labels_bands_and_multiplier():
    bull = {"rate_regime": {"rate_bias": 0.8, "weight": 2.0},
            "catalysts": [{"name": "NFP", "tier": 1, "scheduled_utc": "2026-12-12T13:30:00Z",
                           "actual": 250, "forecast": 150, "event_risk_window": 0.3},
                          {"name": "FOMC", "tier": 1, "scheduled_utc": "2026-12-10T19:00:00Z",
                           "direction_override": 0.6, "event_risk_window": 0.3}]}
    r = compute(bull, None, NOW, BP)
    assert r.label == "BULLISH" and r.band == "HIGH" and r.risk_multiplier == 1.0
    assert any("news" in n for n in r.notes)
    flat = {"rate_regime": {"rate_bias": 0.0}, "catalysts": [
        {"name": "CPI", "tier": 1, "scheduled_utc": "2026-12-18T13:30:00Z", "event_risk_window": 0.5}]}
    r = compute(flat, None, NOW, BP)
    assert r.label == "NEUTRAL" and r.band == "LOW" and r.risk_multiplier == 0.0
    assert r.parts["max_event_risk"] == 0.5


def test_event_risk_decays_after_release():
    doc = {"catalysts": [{"name": "CPI", "tier": 1, "scheduled_utc": "2026-12-16T13:30:00Z",
                          "event_risk_window": 0.4}]}
    assert compute(doc, None, NOW, BP).parts["max_event_risk"] == 0.1


def test_news_decay_and_no_future_headlines():
    items = [{"time_utc": "2026-12-17T11:00:00+00:00", "score": 0.35},
             {"time_utc": "2026-12-15T12:00:00+00:00", "score": -0.35},
             {"time_utc": "2026-12-18T12:00:00+00:00", "score": -0.35}]  # future: ignored
    s, w = news_score(items, NOW, BP)
    assert 0 < s < 1 and 0 < w <= BP["news_weight"]
    assert news_score([], NOW, BP) == (None, 0.0)


def test_catalysts_from_calendar_tiers():
    cal = {"events": [
        {"date": "2026-12-18", "time_et": "08:30", "event": "CPI m/m", "impact": "high", "forecast": "0.3%", "actual": ""},
        {"date": "2026-12-18", "time_et": "10:00", "event": "New Home Sales", "impact": "high", "forecast": "", "actual": ""},
        {"date": "2026-12-18", "time_et": "08:30", "event": "Jobless Claims", "impact": "medium", "forecast": "220K", "actual": ""},
        {"date": "2026-12-18", "time_et": "10:00", "event": "Pending Home Sales", "impact": "medium", "forecast": "", "actual": ""},
        {"date": "2026-12-25", "time_et": "", "event": "Christmas", "impact": "holiday"}]}
    d = catalysts_from_calendar(cal, 0.3)
    tiers = [c["tier"] for c in d["catalysts"]]
    assert tiers == [1, 2, 2, 3]
    assert d["catalysts"][0]["scheduled_utc"] == "2026-12-18T13:30:00Z"
    assert d["catalysts"][0]["forecast"] == 0.3 and d["catalysts"][0]["event_risk_window"] == 0.3


def test_fetch_news_raises_on_premium_message(monkeypatch):
    import io, json as _j
    import pytest
    from brooks.advisor import weekly_bias as wb

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(wb.urllib.request, "urlopen",
                        lambda *a, **k: R(_j.dumps({"Information": "This is a premium endpoint."}).encode()))
    with pytest.raises(RuntimeError, match="premium"):
        wb.fetch_news("k", "QQQ", NOW, 24)
