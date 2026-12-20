"""Backtest pipeline (docs/backtest.md). Rules v0.13.

  validation phase:  python -m brooks.run validate      -> in-sample + validation report, validation gate
  freeze (USER):     python -m brooks.freeze            -> only after the gate passed; then the holdout
                                                           runs automatically, once (monthly summary + gate)
  one split:         python -m brooks.run split in_sample|validation

The holdout is never loaded here unless the rulebook is frozen and the call comes from brooks.freeze.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from brooks.backtest.filters import apply_filters
from brooks.backtest.metrics import _thin, chart_data, dollars, monthly, slices, summarize
from brooks.backtest.simulator import simulate
from brooks.config import ROOT, config_hash, load_params
from brooks.data.loader import load_ohlcv, resample, tag_sessions
from brooks.detectors import BASELINES, DETECTORS, PARAM_BLOCK
from brooks.features.core import build_features
from brooks.risk.mffu import Trade, monte_carlo

REPORTS = ROOT / "reports"
VALIDATION_STATUS = REPORTS / "validation_status.json"
HOLDOUT_STATUS = REPORTS / "holdout_status.json"
SPLITS = ("in_sample", "validation", "holdout")


def split_path(split: str) -> Path:
    return ROOT / "data" / split / "mnq_1m.parquet"


def _load(split: str, p: dict, allow_holdout: bool) -> pd.DataFrame:
    if split == "holdout" and not (allow_holdout and p.get("frozen")):
        raise PermissionError("Holdout is locked: it runs only from `python -m brooks.freeze` (user-triggered).")
    raw = load_ohlcv(split_path(split), allow_holdout=(split == "holdout"))
    a, b = p["data_split"][split]
    td = (raw.index.tz_convert("America/New_York") + pd.Timedelta(hours=6)).date
    keep = (td >= pd.Timestamp(a).date()) & (td <= pd.Timestamp(b).date())
    return raw[keep]


def run_split(split: str, p: dict | None = None, allow_holdout: bool = False, mc: bool = True,
              raw: pd.DataFrame | None = None, news: pd.DataFrame | None = None, early: dict | None = None) -> dict:
    p = p or load_params()
    from brooks.data.calendars import NEWS_CSV, load_early_closes, load_news
    raw = _load(split, p, allow_holdout) if raw is None else raw
    news = load_news(NEWS_CSV) if news is None else news
    early = load_early_closes() if early is None else early
    df5 = tag_sessions(resample(raw, "5min"))
    f = build_features(df5, p)
    rth_days = sorted(set(df5.loc[df5["session"] == "rth", "trading_date"]))
    n_days = len(rth_days)
    main = p["orders"].get("exit_mode", "fixed")
    stress = p["costs"]["stress_slippage_ticks"]
    out = {"split": split, "from": str(rth_days[0]) if rth_days else None, "to": str(rth_days[-1]) if rth_days else None,
           "rth_days": n_days, "exit_mode": main, "strategies": {}}
    for name, det in DETECTORS.items():
        if not p.get(PARAM_BLOCK[name], {}).get("enabled", False):
            continue
        setups = det(df5, p)
        kept, rej = apply_filters(setups, f, p, news)
        s = {"is_baseline": name in BASELINES, "setups_detected": len(setups), "setups_kept": len(kept),
             "rejected": rej, "variants": {}}
        trades_main = None
        for mode in ("fixed", "scale"):
            base = simulate(kept, f, p, mode=mode, news=news, early_close=early, m1=raw)
            st = simulate(kept, f, p, mode=mode, news=news, early_close=early, m1=raw, slip_ticks=stress)
            s["variants"][mode] = {"base": summarize(base, p, n_days), "stress": summarize(st, p, n_days),
                                   "drop_top2": summarize(base, p, n_days, drop_top=2)}
            if mode == main:
                trades_main = base
        s["monthly"] = monthly(trades_main, p) if trades_main else []
        s["slices"] = slices(trades_main) if trades_main else {}
        s["charts"] = chart_data(trades_main)
        if trades_main:   # cumulative $ with project sizing (normal, max 3 MNQ), same order as chart_data
            cu, acc = [], 0.0
            for u in dollars(trades_main, p)[0]:
                acc += u; cu.append(round(acc, 2))
            s["charts"]["equity_usd"] = _thin(cu)
        wk = pd.Series(0, index=pd.Index(sorted({pd.Timestamp(d).to_period("W") for d in rth_days})))
        for t in trades_main or []:
            wk[pd.Timestamp(t.trading_date).to_period("W")] += 1
        s["trades_per_week_median"] = float(wk.median()) if len(wk) else 0.0
        if mc:
            by_day = {d: [] for d in rth_days}
            for t in trades_main:
                by_day.setdefault(t.trading_date, []).append(Trade(0, t.pnl_pts, t.risk_pts, t.mae_pts))
            days = [by_day[d] for d in sorted(by_day)]
            s["mc"] = {m: monte_carlo(days, p, mode=m) for m in ("normal", "recovery")}
            fp = p["monte_carlo"].get("fixed_paths", 2000)
            s["mc_fixed"] = {}
            for n in range(1, p["mffu_pro50k"]["max_micros_eval"] + 1):
                r = monte_carlo(days, p, mode=f"fixed{n}", n_paths=fp)
                s["mc_fixed"][n] = {k: r[k] for k in ("pass", "fail", "timeout", "median_days_to_pass", "median_days_to_fail")}
        out["strategies"][name] = s
    return out


def _check(name, value, op, thr):
    ok = value is not None and ((value > thr) if op == ">" else (value >= thr) if op == ">=" else (value <= thr))
    return {"check": name, "value": value, "op": op, "threshold": thr, "ok": bool(ok)}


def _mc_pass(s: dict, size: str = "normal") -> float | None:
    """MC evaluation pass rate at the gate's sizing: 'normal' (project sizing) or 'fixedN' (N MNQ every trade)."""
    if size == "normal":
        return s.get("mc", {}).get("normal", {}).get("pass")
    fx = s.get("mc_fixed") or {}
    r = fx.get(int(size[5:])) or fx.get(str(int(size[5:])))
    return None if r is None else r["pass"]


def _baseline_pass(split_rep: dict, size: str = "normal") -> float | None:
    for s in split_rep["strategies"].values():
        if s["is_baseline"] and "mc" in s:
            return _mc_pass(s, size)
    return None


def size_ranking(s: dict, base: dict | None, top: int = 3) -> list[dict]:
    """Fixed sizes ranked by MC pass rate over the random baseline at the same size (report only; the user picks)."""
    fx, bfx = s.get("mc_fixed") or {}, (base or {}).get("mc_fixed") or {}
    rows = []
    for n, r in fx.items():
        b = bfx.get(n) or bfx.get(str(n)) or bfx.get(int(n)) or {}
        rows.append({"size": f"fixed{int(n)}", "mnq": int(n), "pass": r["pass"], "fail": r["fail"],
                     "baseline_pass": b.get("pass"), "over_baseline": None if b.get("pass") is None else r["pass"] - b["pass"],
                     "median_days_to_pass": r.get("median_days_to_pass")})
    rows.sort(key=lambda x: (-(x["over_baseline"] if x["over_baseline"] is not None else -9), x["mnq"]))
    return rows[:top]


def gate(kind: str, reps: dict, p: dict) -> dict:
    """kind 'validation' uses reps['in_sample'] + reps['validation']; 'holdout' uses reps['holdout']."""
    g, main = p["gates"][kind], p["orders"].get("exit_mode", "fixed")
    size = g.get("mc_size") or "normal"
    rep = reps[kind]
    base_pass = _baseline_pass(rep, size)
    base_s = next((s for s in rep["strategies"].values() if s["is_baseline"]), None)
    res = {"kind": kind, "baseline_mc_pass": base_pass, "mc_size": size, "candidates": {}}
    for name, s in rep["strategies"].items():
        if s["is_baseline"]:
            continue
        v = s["variants"][main]
        mcp = _mc_pass(s, size)
        over = None if (mcp is None or base_pass is None) else mcp - base_pass
        if kind == "holdout":   # v0.13.11 (U): RR-banded trade minimum, trimmed median R, mean $ per trade at mc_size
            rr = p.get(PARAM_BLOCK.get(name, ""), {}).get("target_r") or p.get(PARAM_BLOCK.get(name, ""), {}).get("bo_target_r") or p["orders"]["target_r"]
            band = "rr_gt2" if rr > 2 else "rr_gt1" if rr > 1 else "rr_le1"
            n_t = v["base"].get("n", 0)
            hit = (v["base"].get("exits", {}).get("target", 0) / n_t) if n_t else None
            be = round(1 / (1 + rr), 4)   # breakeven win rate when every win is a full target and every loss -1R (v0.13.12)
            checks = [_check(f"trades (target {rr:g}R, {band})", n_t, ">=", g["min_trades_by_rr"][band]),
                      _check("median R per trade without best 2 + worst 2", v["base"].get("median_R_trim2"), ">", g["min_median_r_trim2"]),
                      _check(f"full-target hit rate (breakeven 1/(1+{rr:g}R))", hit, ">=", be)]
            dd = v["base"].get("max_dd_usd")
            checks.append(_check("max DD $ (abs)", None if dd is None else -dd, "<=", g["max_dd_usd"]))
            res["candidates"][name] = {"checks": checks, "passed": all(c["ok"] for c in checks),
                                       "mc_pass": mcp, "mc_over_baseline": over}   # MC still reported, not a check
            continue
        mc = _check(f"MC pass - baseline ({size})", over, ">=", g["min_mc_pass_over_baseline"])
        if g.get("mc_check_waived"):   # user-approved waiver (params + CHANGELOG): reported, not blocking
            mc.update(check=mc["check"] + " [waived by user]", ok=True, waived=True)
        checks = [_check("trades", v["base"].get("n", 0), ">=", g["min_trades"]),
                  _check("exp_R net", v["base"].get("exp_R"), ">", g["min_exp_r_net"]), mc]
        if kind == "validation":
            is_exp = reps["in_sample"]["strategies"].get(name, {}).get("variants", {}).get(main, {}).get("base", {}).get("exp_R")
            checks.append(_check("in-sample exp_R", is_exp, ">", g["min_in_sample_exp_r"]))
            if g.get("min_exp_r_drop_top2") is not None:   # null = check removed (v0.13.8)
                checks.append(_check("exp_R without top 2", v["drop_top2"].get("exp_R"), ">=", g["min_exp_r_drop_top2"]))
            checks.append(_check("exp_R at stress slippage", v["stress"].get("exp_R"), ">=", g["min_exp_r_stress"]))
        res["candidates"][name] = {"checks": checks, "passed": all(c["ok"] for c in checks),
                                   "top_sizes": size_ranking(s, base_s)}
    res["passed"] = [n for n, c in res["candidates"].items() if c["passed"]]
    res["status"] = "no_candidate" if not res["candidates"] else ("pass" if res["passed"] else "fail")
    return res


def _meta(p: dict, kind: str) -> dict:
    return {"kind": kind, "rule_version": p["version"], "config_hash": config_hash(p), "frozen": bool(p.get("frozen")),
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "data_split": p["data_split"], "exit_mode": p["orders"].get("exit_mode", "fixed"),
            "strategies_enabled": [n for n in DETECTORS if p.get(PARAM_BLOCK[n], {}).get("enabled", False)]}


def write_report(rep: dict, stem: str) -> tuple[Path, Path]:
    from brooks.backtest.report import render_html
    REPORTS.mkdir(exist_ok=True)
    m = rep["meta"]
    base = f"{stem}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_v{m['rule_version']}_{m['config_hash']}"
    j, h = REPORTS / (base + ".json"), REPORTS / (base + ".html")
    j.write_text(json.dumps(rep, indent=1, default=str))
    h.write_text(render_html(rep))
    return j, h


def validate(p: dict | None = None) -> dict:
    p = p or load_params()
    reps = {s: run_split(s, p) for s in ("in_sample", "validation")}
    rep = {"meta": _meta(p, "validation"), "splits": reps}
    rep["gate"] = gate("validation", reps, p)
    j, h = write_report(rep, "validation")
    status = {"passed": rep["gate"]["status"] == "pass", "status": rep["gate"]["status"],
              "candidates_passed": rep["gate"]["passed"], "rule_version": p["version"],
              "config_hash": config_hash(p), "report_json": str(j.relative_to(ROOT)), "report_html": str(h.relative_to(ROOT)),
              "run_at": rep["meta"]["run_at"]}
    VALIDATION_STATUS.write_text(json.dumps(status, indent=1))
    rep["files"] = {"json": str(j), "html": str(h)}
    return rep


def run_holdout(p: dict) -> dict:
    """Called by brooks.freeze only (rulebook frozen, user-triggered). One run per rule hash."""
    if not p.get("frozen"):
        raise PermissionError("Holdout needs a frozen rulebook (python -m brooks.freeze).")
    h = config_hash(p)
    if HOLDOUT_STATUS.exists() and json.loads(HOLDOUT_STATUS.read_text()).get("config_hash") == h:
        raise PermissionError("The holdout already ran for these rules (one run only). See reports/holdout_status.json.")
    reps = {"holdout": run_split("holdout", p, allow_holdout=True)}
    rep = {"meta": _meta(p, "holdout"), "splits": reps}
    rep["gate"] = gate("holdout", reps, p)
    j, hh = write_report(rep, "holdout")
    status = {"status": rep["gate"]["status"], "candidates_passed": rep["gate"]["passed"],
              "start_mffu_evaluation": rep["gate"]["status"] == "pass", "rule_version": p["version"],
              "config_hash": h, "holdout_from": reps["holdout"]["from"], "holdout_to": reps["holdout"]["to"],
              "report_json": str(j.relative_to(ROOT)), "report_html": str(hh.relative_to(ROOT)), "run_at": rep["meta"]["run_at"]}
    HOLDOUT_STATUS.write_text(json.dumps(status, indent=1))
    rep["files"] = {"json": str(j), "html": str(hh)}
    return rep


def monthly_table(rep: dict, split: str) -> str:
    lines = []
    for name, s in rep["splits"][split]["strategies"].items():
        lines.append(f"{name}{' (baseline)' if s['is_baseline'] else ''}")
        lines.append(f"  {'month':8} {'trades':>6} {'win%':>5} {'net R':>7} {'exp R':>6} {'$ (3 MNQ max)':>13} {'hold min':>8}")
        for r in s["monthly"]:
            lines.append(f"  {r['month']:8} {r['n']:>6} {r['win_rate'] * 100:>5.0f} {r['net_R']:>7.2f} {r['exp_R']:>6.2f} {r['usd']:>13,.0f} {r['hold_min_avg']:>8.0f}")
    return "\n".join(lines)


def gate_text(g: dict) -> str:
    lines = [f"{g['kind'].upper()} GATE: {g['status'].upper()} (baseline MC pass {g['baseline_mc_pass']})"]
    if g["status"] == "no_candidate":
        lines.append("  No candidate strategy is enabled (only the random baseline). Add a strategy first.")
    for n, c in g["candidates"].items():
        lines.append(f"  {n}: {'PASS' if c['passed'] else 'fail'}")
        for k in c["checks"]:
            v = k["value"]
            lines.append(f"    {'ok ' if k['ok'] else 'NO '} {k['check']}: {v if not isinstance(v, float) else round(v, 4)} {k['op']} {k['threshold']}")
        if c.get("top_sizes"):
            lines.append("    top fixed sizes (MC pass - baseline at the same size; you choose gates.*.mc_size):")
            for r in c["top_sizes"]:
                ob = r["over_baseline"]
                lines.append(f"      {r['mnq']:>2} MNQ: pass {r['pass']:.1%} vs baseline {r['baseline_pass'] or 0:.1%} "
                             f"(+{ob:.1%}) · fail {r['fail']:.1%} · median days to pass {r['median_days_to_pass']}" if ob is not None else f"      {r['mnq']} MNQ: pass {r['pass']:.1%}")
    return "\n".join(lines)
