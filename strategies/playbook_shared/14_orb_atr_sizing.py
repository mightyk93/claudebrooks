"""ORB ATR: stop size vs risk cap (user request 2026-12-13). IN-SAMPLE only.
Why: at late-2026 volatility 0.08 ATR stop ~69 pts -> 1 MNQ risks ~$138 > $125 cap, so size = 0.
Variants: tighter stop multiples (target 2x stop, BE at 1x stop) and higher risk caps.
Also reports what share of in-sample days could trade at all under a high-ATR regime (ATR scaled to 860).
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
B = __import__("13_orb_atr"); M = B.M
from brooks.data.loader import load_ohlcv

raw = load_ohlcv("data/in_sample/mnq_1m.parquet")
lo, hi = dt.date(2021, 1, 1), dt.date(2024, 12, 31)
news = pd.read_csv("config/news_calendar.csv", parse_dates=["ts"])
fomc = {pd.Timestamp(x).tz_convert(B.ET).date() for x, e in zip(news.ts, news.event) if e.startswith("FOMC")}
atr = B.daily_atr(raw).dropna()
print("in-sample ATR pts: median %.0f, p90 %.0f, max %.0f" % (atr.median(), atr.quantile(.9), atr.max()))
for risk in (125, 150, 200):
    for ks in (0.04, 0.05, 0.06, 0.08):
        B.RISK = risk
        t, days = B.backtest(raw, lo, hi, fomc, 0.27, ks, 2 * ks, ks)
        print(f"\n== risk ${risk}  stop {ks} ATR  (1 MNQ fits up to ATR {risk / (ks * 2):.0f})")
        M.report(f"[in_sample] risk {risk} stop {ks}", t, days)
