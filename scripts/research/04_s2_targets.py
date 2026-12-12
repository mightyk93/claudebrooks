import copy, collections
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import wedge
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
VAR = [("3R (current)", 3.0, "fixed"), ("2R", 2.0, "fixed"), ("1R", 1.0, "fixed"),
       ("scale-out: half 1R, BE, rest 3R/MM", 3.0, "scale")]
tot = collections.defaultdict(float)
for split in ("in_sample", "validation"):
    m5 = tag_sessions(resample(load_ohlcv(f"data/{split}/mnq_1m.parquet"), "5min")); f = build_features(m5, P)
    st, _ = apply_filters(wedge.detect(m5, P), f, P, news)
    for name, r, mode in VAR:
        q = copy.deepcopy(P); q["orders"]["target_r"] = r
        for slip_label, slip in (("", None), (" [2-tick stress]", 2)):
            tr = simulate(st, f, q, mode=mode, news=news, early_close=early, slip_ticks=slip)
            sm, sm2 = summarize(tr), summarize(tr, 2)
            if not slip_label: tot[name] += sm["total_R"]
            print(f"{split:10s} {name+slip_label:50s} n={sm['n']:3d} win={sm['win_rate']:.2f} exp={sm['exp_R']:+.3f}R total={sm['total_R']:+6.1f}R drop-top2 exp={sm2['exp_R']:+.3f} maxLstreak={sm['max_loss_streak']}")
print("\nTotal R in-sample+validation:", {k: round(v, 1) for k, v in tot.items()})
