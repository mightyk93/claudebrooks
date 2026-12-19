"""MNQ weekly bias + confidence (advisory). Spec: docs/mnq_weekly_bias.md.

Deterministic: the same catalysts.json, news and clock give the same answer.
Weights and bands live in rules/params.yaml -> bias. The risk multiplier is
ADVISORY ONLY until a rule change wires it into src/brooks/risk (it can only
reduce size: 1.0x / 0.5x / 0x, never increase it).

Usage:
  python -m brooks.advisor.weekly_bias --write-template journal/bias/catalysts.json
  python -m brooks.advisor.weekly_bias --from-calendar journal/bias/catalysts.json
  python -m brooks.advisor.weekly_bias --catalysts-file journal/bias/catalysts.json [--offline] [--json] [--log]

Live news needs ALPHAVANTAGE_API_KEY in the environment or in the gitignored .env (never committed)
and the host www.alphavantage.co allowed by the network. Without it the news
component is left out (no fake sample headlines: they would move the score).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from brooks.config import ROOT, load_params

DEFAULT_FILE = ROOT / "journal" / "bias" / "catalysts.json"
LOG_FILE = ROOT / "journal" / "bias" / "log.csv"
AV_URL = "https://www.alphavantage.co/query"

TEMPLATE = {
    "rate_regime": {"rate_bias": 0.0, "weight": 2.0,
                    "note": "+1 dovish tailwind (cuts priced in, 10Y falling) ... -1 hawkish headwind"},
    "catalysts": [
        {"name": "US CPI / Inflation Release", "tier": 1, "scheduled_utc": "2026-12-18T13:30:00Z",
         "actual": None, "forecast": None, "direction_override": None, "event_risk_window": 0.3},
        {"name": "Initial Jobless Claims", "tier": 2, "scheduled_utc": "2026-12-17T13:30:00Z",
         "actual": None, "forecast": None, "direction_override": None, "event_risk_window": 0.0},
    ],
}

TIER1 = re.compile(r"\b(cpi|consumer price index|core pce|personal consumption expenditure|non-?farm|nfp|fomc|"
                   r"federal funds|fed interest rate|rate decision)", re.I)
TIER2 = re.compile(r"\b(jobless claims|ism|pmi|retail sales|gross domestic product|gdp|ppi|producer price|jolts|adp|"
                   r"michigan|durable goods|average hourly)", re.I)


@dataclass
class Result:
    bias: float
    label: str
    confidence: float
    band: str
    risk_multiplier: float
    parts: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"bias": round(self.bias, 3), "label": self.label, "confidence": round(self.confidence, 1),
                "band": self.band, "risk_multiplier": self.risk_multiplier, "parts": self.parts,
                "notes": self.notes, "advisory_only": True}


def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _parse_t(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def polarity(name: str, inverted: list[str]) -> int:
    """+1: a beat is bullish for MNQ. -1: a hot print is bearish (inflation, claims...)."""
    n = name.lower()
    return -1 if any(k in n for k in inverted) else 1


def catalyst_score(c: dict, bp: dict) -> float | None:
    """Direction in [-1, 1], or None when the event has no view yet (unprinted, no override)."""
    if c.get("direction_override") is not None:
        return _clip(float(c["direction_override"]))
    a, f = c.get("actual"), c.get("forecast")
    if a is None or f is None:
        return None
    rel = (float(a) - float(f)) / max(abs(float(f)), bp["surprise_abs_floor"])
    return _clip(polarity(c.get("name", ""), bp["inverted_keywords"]) * rel * bp["surprise_gain"])


def news_score(items: list[dict], now: datetime, bp: dict) -> tuple[float | None, float]:
    """Time-decayed mean sentiment in [-1, 1] and its effective weight (0 when no news)."""
    num = den = 0.0
    for it in items:
        t = _parse_t(it.get("time_utc"))
        if t is None or t > now:
            continue  # never use a headline from the future
        age_h = (now - t).total_seconds() / 3600
        d = 0.5 ** (age_h / bp["news_half_life_h"])
        num += d * _clip(float(it["score"]) / bp["news_score_scale"])
        den += d
    if den == 0:
        return None, 0.0
    return num / den, bp["news_weight"] * min(1.0, den / bp["news_full_coverage"])


def compute(doc: dict, news: list[dict] | None, now: datetime, bp: dict) -> Result:
    comps: list[tuple[str, float, float]] = []  # (name, score, weight)
    notes: list[str] = []
    rr = doc.get("rate_regime") or {}
    if rr.get("rate_bias") is not None:
        comps.append(("rate_regime", _clip(float(rr["rate_bias"])), float(rr.get("weight", bp["rate_weight"]))))
    cat_w = 0.0
    risk = 0.0
    for c in doc.get("catalysts", []):
        t = _parse_t(c.get("scheduled_utc"))
        printed = c.get("actual") is not None and c.get("forecast") is not None
        passed = t is not None and t <= now
        r = float(c.get("event_risk_window") or 0.0)
        if passed or printed:
            r *= bp["post_event_risk_decay"]
        risk = max(risk, _clip(r, 0.0, 1.0))
        s = catalyst_score(c, bp)
        if s is None:
            continue
        w = bp["tier_weights"][int(c.get("tier", 3))] * (bp["printed_boost"] if printed else 1.0)
        comps.append((c.get("name", "event"), s, w))
        cat_w += w
    if news is None:
        notes.append("news: left out (offline or no ALPHAVANTAGE_API_KEY)")
    else:
        ns, nw = news_score(news, now, bp)
        if ns is None:
            notes.append("news: no headlines in range")
        else:
            comps.append(("news", ns, nw))
    tw = sum(w for _, _, w in comps)
    bias = sum(s * w for _, s, w in comps) / tw if tw else 0.0
    th = bp["label_threshold"]
    label = "BULLISH" if bias >= th else "BEARISH" if bias <= -th else "NEUTRAL"
    sign = (bias > 0) - (bias < 0)
    agree = (sum(w for _, s, w in comps if s * sign > 0) / tw) if (tw and sign) else 0.0
    mag = min(1.0, abs(bias) / bp["magnitude_full"])
    strength = min(1.0, cat_w / bp["catalyst_full_weight"])
    cw = bp["confidence_weights"]
    conf = 100 * _clip(cw["magnitude"] * mag + cw["agreement"] * agree + cw["catalyst"] * strength
                       - cw["event_risk_penalty"] * risk, 0.0, 1.0)
    bands = bp["bands"]
    if conf >= bands["high"]:
        band, mult = "HIGH", bp["risk_multiplier"]["high"]
    elif conf >= bands["moderate"]:
        band, mult = "MODERATE", bp["risk_multiplier"]["moderate"]
    else:
        band, mult = "LOW", bp["risk_multiplier"]["low"]
    parts = {"components": [{"name": n, "score": round(s, 3), "weight": round(w, 3)} for n, s, w in comps],
             "magnitude": round(mag, 3), "agreement": round(agree, 3), "catalyst_strength": round(strength, 3),
             "max_event_risk": round(risk, 3)}
    return Result(bias, label, conf, band, mult, parts, notes)


# ---------- inputs ----------

def fetch_news(api_key: str, tickers: str, now: datetime, lookback_h: int) -> list[dict]:
    """One request per ticker: a comma list returns only articles that mention ALL tickers."""
    since = (now - timedelta(hours=lookback_h)).strftime("%Y%m%dT%H%M")
    out, seen = [], set()
    for tk in [t.strip() for t in tickers.split(",") if t.strip()]:
        q = urllib.parse.urlencode({"function": "NEWS_SENTIMENT", "tickers": tk, "time_from": since,
                                    "limit": 50, "apikey": api_key})
        req = urllib.request.Request(f"{AV_URL}?{q}", headers={"User-Agent": "mnq-cockpit/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            payload = json.load(r)
        if "feed" not in payload:  # premium-only, rate limit or bad key: say so instead of "no headlines"
            msg = payload.get("Information") or payload.get("Note") or payload.get("Error Message") or "no feed"
            raise RuntimeError(f"Alpha Vantage: {str(msg)[:120]}")
        for a in payload.get("feed", []):
            key = a.get("url") or a.get("title")
            if key in seen:
                continue
            seen.add(key)
            try:
                t = datetime.strptime(a["time_published"], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                out.append({"time_utc": t.isoformat(), "score": float(a["overall_sentiment_score"]),
                            "title": str(a.get("title", ""))[:160]})
            except (KeyError, ValueError):
                continue
    return out


def catalysts_from_calendar(cal: dict, default_risk: float) -> dict:
    """Turn the cockpit calendar document (brooks.data.calendar_fetch) into a catalysts.json."""
    from zoneinfo import ZoneInfo
    et = ZoneInfo("America/New_York")
    cats = []
    for e in cal.get("events", []):
        if e.get("impact") not in ("high", "medium") or not e.get("time_et"):
            continue
        t = datetime.strptime(f"{e['date']} {e['time_et']}", "%Y-%m-%d %H:%M").replace(tzinfo=et)
        name = e["event"]
        tier = 1 if (e["impact"] == "high" and TIER1.search(name)) else 2 if (e["impact"] == "high" or TIER2.search(name)) else 3

        def num(v):
            m = re.match(r"^\s*(-?\d+(?:\.\d+)?)", str(v or ""))
            return float(m.group(1)) if m else None
        cats.append({"name": e["event"], "tier": tier,
                     "scheduled_utc": t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "actual": num(e.get("actual")), "forecast": num(e.get("forecast")),
                     "direction_override": None, "event_risk_window": default_risk if tier == 1 else 0.0})
    return {"rate_regime": dict(TEMPLATE["rate_regime"]), "catalysts": cats}


def format_text(r: Result, now: datetime) -> str:
    L = [f"MNQ weekly bias · {now.strftime('%Y-%m-%d %H:%M UTC')}",
         f"  Bias        {r.bias:+.2f}  {r.label}",
         f"  Confidence  {r.confidence:.0f}%  {r.band}  -> risk multiplier {r.risk_multiplier:.1f}x (advisory)",
         f"  Magnitude {r.parts['magnitude']:.2f} · agreement {r.parts['agreement']:.2f} · "
         f"catalysts {r.parts['catalyst_strength']:.2f} · event risk {r.parts['max_event_risk']:.2f}",
         "  Components:"]
    for c in r.parts["components"]:
        L.append(f"    {c['score']:+.2f} × {c['weight']:.2f}  {c['name']}")
    v = r.parts.get("vix")
    if v:
        L.append(f"  VIX         {v['close']:.2f} ({v['date']}) vs 20d MA {v['ma']:.2f} ({v['vs_ma']:+.0%}) "
                 f"{v['state']} -> {r.parts['vix_confirmation']}")
    elif "vix" in r.parts:
        L.append("  VIX         no data -> NO_DATA")
    L += [f"  Note: {n}" for n in r.notes]
    return "\n".join(L)


def append_log(r: Result, now: datetime, path: Path = LOG_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_utc", "bias", "label", "confidence", "band", "risk_multiplier", "event_risk", "n_components"])
        w.writerow([now.strftime("%Y-%m-%dT%H:%M:%SZ"), f"{r.bias:.3f}", r.label, f"{r.confidence:.1f}", r.band,
                    r.risk_multiplier, r.parts["max_event_risk"], len(r.parts["components"])])


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Read KEY=VALUE lines from the gitignored .env (never committed). Real env vars win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="MNQ weekly bias + confidence (advisory)")
    ap.add_argument("--write-template", metavar="PATH")
    ap.add_argument("--from-calendar", metavar="PATH", help="write catalysts.json from the live USD calendar")
    ap.add_argument("--catalysts-file", metavar="PATH", default=str(DEFAULT_FILE))
    ap.add_argument("--offline", action="store_true", help="skip live news")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--log", action="store_true", help=f"append the result to {LOG_FILE.relative_to(ROOT)}")
    ap.add_argument("--now", help="ISO time (UTC) to evaluate at; default: now")
    a = ap.parse_args(argv)
    bp = load_params()["bias"]
    if a.write_template:
        Path(a.write_template).parent.mkdir(parents=True, exist_ok=True)
        Path(a.write_template).write_text(json.dumps(TEMPLATE, indent=2) + "\n")
        print(f"wrote {a.write_template}")
        return 0
    if a.from_calendar:
        from brooks.data.calendar_fetch import fetch, to_doc
        doc = catalysts_from_calendar(to_doc(fetch(7)), bp["default_event_risk"])
        Path(a.from_calendar).parent.mkdir(parents=True, exist_ok=True)
        Path(a.from_calendar).write_text(json.dumps(doc, indent=2) + "\n")
        print(f"wrote {a.from_calendar} ({len(doc['catalysts'])} events). Set rate_regime.rate_bias by hand.")
        return 0
    now = _parse_t(a.now) if a.now else datetime.now(timezone.utc)
    doc = json.loads(Path(a.catalysts_file).read_text())
    news = None
    news_err = None
    load_dotenv()
    key = os.environ.get("ALPHAVANTAGE_API_KEY")
    if key and not a.offline:
        try:
            news = fetch_news(key, bp["news_tickers"], now, bp["news_lookback_h"])
        except Exception as e:  # network blocked, premium-only or API limit: fall back cleanly
            print(f"news fetch failed ({type(e).__name__}: {str(e)[:140]}); continuing without news", file=sys.stderr)
            news_err = str(e)[:90]
    r = compute(doc, news, now, bp)
    from brooks.advisor import vix as vixm
    vs = vixm.vix_state(vixm.load(offline=a.offline), now, bp["vix"])
    r.parts["vix"] = vs
    r.parts["vix_confirmation"] = vixm.confirm(r.label, vs and vs["state"])
    if r.parts["vix_confirmation"] == "CONFLICT":
        r.risk_multiplier = min(r.risk_multiplier, bp["vix"]["conflict_multiplier_cap"])
    if news_err:
        r.notes = [f"news: left out ({news_err})" if n.startswith("news:") else n for n in r.notes]
    if a.log:
        append_log(r, now)
    print(json.dumps(r.to_dict(), indent=2) if a.json else format_text(r, now))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
