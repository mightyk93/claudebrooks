import copy, sys
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import h2l2_breakout as s1, failed_breakout as s3
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
split = sys.argv[1]; only = sys.argv[2:] or None
m5 = tag_sessions(resample(load_ohlcv(f"data/{split}/mnq_1m.parquet"), "5min")); f = build_features(m5, P)
CANDS = [("S1 v0.5 (trend only)", s1, {}, "s1_h2l2"), ("S1 wide (unclear allowed)", s1, dict(allow_unclear=True), "s1_h2l2"),
         ("S3 failed breakout", s3, {}, "s3_failed_bo")]
for name, mod, upd, blk in CANDS:
    if only and not any(o in name for o in only): continue
    for tr_r in (2.0, 3.0):
        q = copy.deepcopy(P); q[blk].update(upd); q["orders"]["target_r"] = tr_r
        st, _ = apply_filters(mod.detect(m5, q), f, q, news)
        out = []
        for slip in (None, 2):
            tr = simulate(st, f, q, news=news, early_close=early, slip_ticks=slip); out.append((summarize(tr), summarize(tr, 2)))
        (a, a2), (b, _) = out
        if a.get("n", 0) == 0: print(f"{split:10s} {name:28s} {tr_r:.0f}R n=0"); continue
        flag = "MEETS 60%" if a["win_rate"] >= 0.60 and tr_r == 2 else ""
        print(f"{split:10s} {name:28s} {tr_r:.0f}R n={a['n']:3d} win={a['win_rate']:.2f} exp={a['exp_R']:+.3f}R total={a['total_R']:+6.1f}R "
              f"no-top2={a2['exp_R']:+.3f} 2tick={b['exp_R']:+.3f} maxLstreak={a['max_loss_streak']} {flag}")
