import copy, sys
from brooks.config import load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import DETECTORS, PARAM_BLOCK
from brooks.features.core import build_features
from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.data.calendars import load_news, load_early_closes
P = load_params(); news = load_news(); early = load_early_closes()
split = sys.argv[1]; only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
windows = sys.argv[3].split(",") if len(sys.argv) > 3 else ["11:30", "15:00"]
m5 = tag_sessions(resample(load_ohlcv(f"data/{split}/mnq_1m.parquet"), "5min")); f = build_features(m5, P)
days = m5[m5.session == "rth"].trading_date.nunique()
print(f"{split}: {days} RTH days")
for name, det in DETECTORS.items():
    if only and name not in only: continue
    raw = det(m5, P)
    for we in windows:
        q0 = copy.deepcopy(P); q0["filters"]["window_end_et"] = we
        st, _ = apply_filters(raw, f, q0, news)
        line = f"  {name:18s} 09:30-{we} setups={len(st):4d}"
        for r in (1.0, 1.5, 2.0):
            q = copy.deepcopy(q0); q["orders"]["target_r"] = r
            tr = simulate(st, f, q, news=news, early_close=early); a = summarize(tr)
            if not a.get("n"): continue
            extra = ""
            if r == 1.5:
                a2 = summarize(tr, 2); b = summarize(simulate(st, f, q, news=news, early_close=early, slip_ticks=2))
                extra = f" [no-top2 {a2['exp_R']:+.2f}, 2tick {b['exp_R']:+.2f}, {a['n']/days:.2f}/day]" + (" PASS" if a["win_rate"] >= .55 and a["exp_R"] > 0 else "")
            line += f" | {r}R n={a['n']} win={a['win_rate']:.2f} exp={a['exp_R']:+.3f}{extra}"
        print(line)
