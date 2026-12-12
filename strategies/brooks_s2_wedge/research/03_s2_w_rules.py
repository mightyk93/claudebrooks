import copy, collections, pandas as pd
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import wedge
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
VAR = {"baseline": {}, "W1 confirm entry": dict(w1_flat_ema_bars=10), "W2 TP 4.0ATR": dict(tp_cap_atr=4.0),
       "W2 TP 200pts": dict(tp_cap_pts=200.0), "W3 skip momentum": dict(w3_min_full_bodies=4),
       "W1+W2(ATR)+W3": dict(w1_flat_ema_bars=10, tp_cap_atr=4.0, w3_min_full_bodies=4)}
tot = collections.defaultdict(float)
for split in ("in_sample", "validation"):
    m5 = tag_sessions(resample(load_ohlcv(f"data/{split}/mnq_1m.parquet"), "5min")); f = build_features(m5, P)
    for name, v in VAR.items():
        q = copy.deepcopy(P); q["s2_wedge"].update(v)
        st, _ = apply_filters(wedge.detect(m5, q), f, q, news)
        tr = simulate(st, f, q, news=news, early_close=early); sm = summarize(tr); sm2 = summarize(tr, 2)
        ex = collections.Counter(t.exit_reason for t in tr)
        tot[name] += sm.get("total_R", 0)
        print(f"{split:10s} {name:16s} setups={len(st):3d} trades={sm.get('n',0):3d} win={sm.get('win_rate',0):.2f} exp={sm.get('exp_R',0):+.3f}R total={sm.get('total_R',0):+6.1f}R "
              f"drop-top2 exp={sm2.get('exp_R',0):+.3f} maxLstreak={sm.get('max_loss_streak',0)} exits={dict(ex)}")
print("\nTotal R in-sample+validation:", {k: round(v, 1) for k, v in tot.items()})
