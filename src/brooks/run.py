"""CLI: detect -> filter -> simulate -> report.

  python -m brooks.run --data data/in_sample/mnq_1m.csv [--mode scale] [--export-labels]

Holdout is refused unless params are frozen AND --run-holdout is passed
(only after the user explicitly says "run holdout").
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from brooks.backtest.filters import apply_filters
from brooks.backtest.simulator import simulate, summarize
from brooks.config import ROOT, config_hash, load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import DETECTORS
from brooks.features.core import build_features
from brooks.risk.mffu import Trade, monte_carlo


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--news", help="CSV with ts (UTC), event (default config/news_calendar.csv)")
    ap.add_argument("--mode", choices=["fixed", "scale"], default="fixed")
    ap.add_argument("--export-labels", action="store_true")
    ap.add_argument("--run-holdout", action="store_true")
    ap.add_argument("--mc-paths", type=int, default=2000)
    a = ap.parse_args(argv)

    p = load_params()
    if a.run_holdout and not p.get("frozen"):
        raise SystemExit("Refusing holdout: rules/params.yaml is not frozen.")
    raw = load_ohlcv(a.data, allow_holdout=a.run_holdout)
    df5 = tag_sessions(resample(raw, "5min"))
    from brooks.data.calendars import NEWS_CSV, load_early_closes, load_news
    news = load_news(a.news or NEWS_CSV)
    early = load_early_closes()
    f = build_features(df5, p)

    from brooks.backtest.simulator import SETUP_PARAM_BLOCK
    active = {n: d for n, d in DETECTORS.items() if p.get(SETUP_PARAM_BLOCK[n], {}).get("enabled", True)}
    setups = [s for det in active.values() for s in det(df5, p)]
    kept, rej = apply_filters(setups, f, p, news)
    report = {"setups_enabled": list(active), "news_events": int(len(news)), "news_types": sorted(news["event"].unique()),
              "rule_version": p["version"], "config_hash": config_hash(p), "data": a.data, "mode": a.mode,
              "run_at": datetime.now(timezone.utc).isoformat(), "setups_detected": len(setups),
              "setups_kept": len(kept), "rejected": rej, "by_setup": {}}
    all_trades = []
    for name in active:
        tr = simulate([s for s in kept if s.setup == name], f, p, mode=a.mode, news=news, early_close=early)
        stress = simulate([s for s in kept if s.setup == name], f, p, mode=a.mode, news=news, early_close=early,
                          slip_ticks=p["costs"]["stress_slippage_ticks"])
        all_trades += tr
        report["by_setup"][name] = {"base": summarize(tr), "drop_top2": summarize(tr, 2),
                                    "stress_slippage": summarize(stress),
                                    "by_regime": {r: summarize([t for t in tr if t.regime == r])
                                                  for r in sorted({t.regime for t in tr})}}
    report["all"] = {"base": summarize(all_trades), "drop_top2": summarize(all_trades, 2)}
    days = sorted({t.trading_date for t in all_trades})
    tpd = len(all_trades) / max(1, len(set(df5["trading_date"])))
    mc_trades = [Trade(0, t.pnl_pts, t.risk_pts, t.mae_pts) for t in all_trades]
    report["mffu_pro50k_mc"] = monte_carlo(mc_trades, p, n_paths=a.mc_paths, trades_per_day=tpd) if mc_trades else None
    report["trading_days_with_trades"] = len(days)

    if a.export_labels:
        from brooks.labeling.export import export
        report["labels_added"] = export(kept, p["version"])

    out = ROOT / "reports" / f"run_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{report['config_hash']}.json"
    out.write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str))
    print(f"\nReport: {out}")


if __name__ == "__main__":
    main()
