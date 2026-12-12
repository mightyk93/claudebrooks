import copy, collections, pandas as pd
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import h2l2_breakout as s1
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
VAR = {"v0.3 baseline": {}, "C1 pullback<=3.0ATR": dict(max_pullback_atr=3.0), "C1 pullback<=2.5ATR": dict(max_pullback_atr=2.5),
       "C1 pullback<=4.0ATR": dict(max_pullback_atr=4.0), "C4 ratio>=4": dict(shallow_pb_stop_ratio=4.0),
       "C1(3.0)+C4": dict(max_pullback_atr=3.0, shallow_pb_stop_ratio=4.0)}
data = {}
for s in ("in_sample", "validation"):
    m5 = tag_sessions(resample(load_ohlcv(f"data/{s}/mnq_1m.parquet"), "5min")); data[s] = (m5, build_features(m5, P))
tot = collections.defaultdict(float)
for label, we in (("09:30-11:30 (as written)", "11:30"), ("robustness 09:30-14:00", "14:00")):
    print("\n==", label)
    for split, (m5, f) in data.items():
        for name, v in VAR.items():
            q = copy.deepcopy(P); q["filters"]["window_end_et"] = we; q["s1_h2l2"].update(v)
            st, rej = apply_filters(s1.detect(m5, q), f, q, news)
            tr = simulate(st, f, q, news=news, early_close=early); sm = summarize(tr)
            tot[(label, name)] += sm.get("total_R", 0)
            print(f"  {split:10s} {name:22s} n={sm.get('n',0):3d} win={sm.get('win_rate',0):.2f} exp={sm.get('exp_R',0):+.2f}R total={sm.get('total_R',0):+5.1f}R  wide-stop rejects={rej.get('stop_too_wide',0)}")
print("\nTotal R (in-sample + validation):")
for (label, name), v in tot.items(): print(f"  {label:26s} {name:22s} {v:+.1f}R")
