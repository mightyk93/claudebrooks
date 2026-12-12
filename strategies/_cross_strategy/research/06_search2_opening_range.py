import copy, sys, collections
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import opening_range as orr
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
split = sys.argv[1]; only = sys.argv[2:] or None
m5 = tag_sessions(resample(load_ohlcv(f"data/{split}/mnq_1m.parquet"), "5min")); f = build_features(m5, P)
for name, det in (("OR1 opening reversal", orr.detect_or1), ("OR2 breakout pullback", orr.detect_or2)):
    if only and not any(o in name for o in only): continue
    st, rej = apply_filters(det(m5, P), f, P, news)
    print(f"\n{split} {name}: {len(st)} setups after filters, rejected {rej}")
    for tr_r in (1.0, 2.0, 3.0):
        q = copy.deepcopy(P); q["orders"]["target_r"] = tr_r
        tr = simulate(st, f, q, news=news, early_close=early); a, a2 = summarize(tr), summarize(tr, 2)
        b = summarize(simulate(st, f, q, news=news, early_close=early, slip_ticks=2))
        if not a.get("n"): continue
        print(f"  {tr_r:.0f}R n={a['n']:3d} win={a['win_rate']:.2f} exp={a['exp_R']:+.3f}R total={a['total_R']:+6.1f}R no-top2={a2['exp_R']:+.3f} 2tick={b['exp_R']:+.3f} maxLstreak={a['max_loss_streak']}"
              + ("  MEETS 60%" if tr_r == 2 and a["win_rate"] >= .6 else ""))
        if tr_r == 2:
            by = collections.defaultdict(list)
            for t, s in zip(tr, [x for x in st if x.signal_ts in {t.signal_ts for t in tr}]): pass
            sig = {s.signal_ts: s for s in st}
            for t in tr:
                s = sig[t.signal_ts]
                by["with HTF" if s.htf_bias * s.direction > 0 else "against/flat HTF"].append(t.r_net)
                by[f"regime {s.regime}"].append(t.r_net)
                by["long" if s.direction == 1 else "short"].append(t.r_net)
            print("     2R by group: " + "; ".join(f"{k}: n={len(v)} exp={sum(v)/len(v):+.2f}" for k, v in sorted(by.items())))
