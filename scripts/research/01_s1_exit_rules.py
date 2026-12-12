import copy, collections, pandas as pd
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import h2l2_breakout as s1
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
VAR = {"baseline": dict(time_exit_bars=None, be_after_closes=None),
       "R1 2h exit": dict(time_exit_bars=24, be_after_closes=None),
       "R2 BE+0.5 after >6 closes": dict(time_exit_bars=None, be_after_closes=6, be_offset_pts=0.5),
       "R1+R2": dict(time_exit_bars=24, be_after_closes=6, be_offset_pts=0.5)}
def load(split):
    m5 = tag_sessions(resample(load_ohlcv(f"data/{split}/mnq_1m.parquet"), "5min"))
    return m5, build_features(m5, P)
data = {s: load(s) for s in ("in_sample", "validation")}
for label, window_end in (("trade window 09:30-11:30 (rules as written)", "11:30"), ("robustness: window widened to 09:30-14:00", "14:00")):
    print("\n==", label)
    for split, (m5, f) in data.items():
        q0 = copy.deepcopy(P); q0["filters"]["window_end_et"] = window_end
        setups, _ = apply_filters(s1.detect(m5, q0), f, q0, news)
        for name, v in VAR.items():
            q = copy.deepcopy(q0); q["s1_h2l2"].update(v)
            tr = simulate(setups, f, q, news=news, early_close=early)
            sm = summarize(tr); ex = collections.Counter(t.exit_reason for t in tr)
            print(f"  {split:10s} {name:28s} n={sm.get('n',0):3d} win={sm.get('win_rate',0):.2f} exp={sm.get('exp_R',0):+.2f}R total={sm.get('total_R',0):+.1f}R  exits={dict(ex)}")
