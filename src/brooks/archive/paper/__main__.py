"""CLI (ORB fade, rules v0.11): python -m brooks.archive.paper {plan,manage,log,summary} ...
midday: EXPERIMENTAL midday box breakout (v0.12, failed validation, paper only)."""
from __future__ import annotations

import argparse, csv, datetime as dt, os
import pandas as pd

from brooks.archive.paper import load_archive_params as load_params
from brooks.archive.paper import midday, orb

JOURNAL = "journal/paper_orb.csv"
COLS = ["date", "side", "atr", "range_pts", "signal_close_et", "qty", "limit", "stop", "entry", "exit", "exit_reason",
        "pnl_usd", "followed_rules", "notes"]


def _now(a): return pd.Timestamp(a.now, tz="UTC") if a.now else pd.Timestamp.now(tz="UTC")


def cmd_plan(a):
    p = load_params(); now = _now(a)
    b5 = orb.load_bars(a.bars, now)
    today = dt.date.fromisoformat(a.date) if a.date else now.tz_convert(orb.ET).date()
    print(orb.alert_text(orb.plan_today(b5, today, p, a.atr, a.fomc), p))


def cmd_midday(a):
    p = load_params(); now = _now(a)
    b5 = orb.load_bars(a.bars, now)
    today = dt.date.fromisoformat(a.date) if a.date else now.tz_convert(orb.ET).date()
    print(midday.alert_text(midday.plan_midday(b5, today, p, a.atr, a.fomc), p))


def cmd_manage(a):
    p = load_params(); now = _now(a); o = p["orb_atr"]
    b5 = orb.load_bars(a.bars, now)
    ets = pd.Timestamp(a.entry_time, tz=orb.ET).tz_convert("UTC") if pd.Timestamp(a.entry_time).tzinfo is None else pd.Timestamp(a.entry_time)
    print(orb.manage_advice(b5, 1 if a.side == "long" else -1, a.fill, ets, a.stop, o, a.target))


def cmd_log(a):
    os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
    new = not os.path.exists(JOURNAL)
    if a.no_trade:
        row = dict(date=a.date, exit_reason=f"NO_TRADE:{a.no_trade}", pnl_usd=0, qty=0, followed_rules=a.followed, notes=a.notes or "")
    else:
        sg = 1 if a.side == "long" else -1
        pnl = a.qty * ((a.exit - a.entry) * sg * orb.PV - orb.COMM)
        row = dict(date=a.date, side=a.side, atr=a.atr, range_pts=a.range_pts, signal_close_et=a.signal_close, qty=a.qty, limit=a.limit, stop=a.stop,
                   entry=a.entry, exit=a.exit, exit_reason=a.reason, pnl_usd=round(pnl, 2), followed_rules=a.followed, notes=a.notes or "")
    with open(JOURNAL, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new: w.writeheader()
        w.writerow({k: row.get(k, "") for k in COLS})
    print("logged:", row)


def cmd_summary(a):
    if not os.path.exists(JOURNAL): print("No journal yet."); return
    d = pd.read_csv(JOURNAL); t = d[~d.exit_reason.astype(str).str.startswith("NO_TRADE")]
    days = d.date.nunique(); pnl = d.groupby("date").pnl_usd.sum()
    eq = pnl.cumsum(); dd = (eq - eq.cummax()).min()
    viol = (d.followed_rules.astype(str).str.upper().str.startswith("N")).mean()
    print(f"Days logged {days} | trades {len(t)} | win {((t.pnl_usd > 0).mean() if len(t) else 0):.0%} | "
          f"total ${pnl.sum():,.0f} | avg/trade ${t.pnl_usd.mean() if len(t) else 0:+.1f} | green days {(pnl > 0).mean():.0%} | "
          f"max DD ${dd:,.0f} | rule violations {viol:.0%}")
    print("Backtest expectation (v0.11 fade, 1 MNQ): in-sample 2021–24 465 trades (~0.46/day), 38% wins, −$0.77/day, "
          "Sharpe −0.20, max DD −$2,211; validation 2025–mid-2026 −$4.20/day (no edge; v0.10 10:10 range was better).")
    n = len(t)
    if n >= 60:
        verdict = "CONTINUE" if t.pnl_usd.mean() > 0 and dd > -1500 and viol <= 0.10 else "STOP / REVIEW (criteria in docs/paper_trading_orb.md)"
        print(f"Checkpoint (≥60 trades): {verdict}")
    else:
        print(f"{60 - n} more trades until the first checkpoint.")


def main():
    ap = argparse.ArgumentParser(prog="brooks.archive.paper"); sub = ap.add_subparsers(required=True)
    for name, fn in (("plan", cmd_plan), ("manage", cmd_manage)):
        s = sub.add_parser(name); s.set_defaults(fn=fn)
        s.add_argument("--bars", required=True); s.add_argument("--now", help="UTC ISO; default now")
        if name == "plan":
            s.add_argument("--date"); s.add_argument("--atr", type=float, help="override 14-session ATR (pts)")
            s.add_argument("--fomc", action="store_true")
        else:
            s.add_argument("--side", choices=["long", "short"], required=True); s.add_argument("--fill", type=float, required=True)
            s.add_argument("--entry-time", dest="entry_time", required=True, help="ET naive or ISO with offset")
            s.add_argument("--stop", type=float, required=True, help="SL price from the plan")
            s.add_argument("--target", type=float, help="TP price from the plan; default 1.5 x stop distance from the fill")
    s = sub.add_parser("midday", help="EXPERIMENTAL midday box breakout (failed validation; paper only)")
    s.set_defaults(fn=cmd_midday)
    s.add_argument("--bars", required=True); s.add_argument("--now", help="UTC ISO; default now"); s.add_argument("--date")
    s.add_argument("--atr", type=float, help="override 14-session ATR (pts)"); s.add_argument("--fomc", action="store_true")
    s = sub.add_parser("log"); s.set_defaults(fn=cmd_log)
    s.add_argument("--date", required=True); s.add_argument("--no-trade"); s.add_argument("--side", choices=["long", "short"])
    s.add_argument("--atr", type=float); s.add_argument("--range-pts", type=float); s.add_argument("--signal-close")
    s.add_argument("--qty", type=int); s.add_argument("--limit", type=float); s.add_argument("--stop", type=float); s.add_argument("--entry", type=float); s.add_argument("--exit", type=float)
    s.add_argument("--reason", choices=["TP", "SL", "FLAT", "NEWS", "MANUAL"]); s.add_argument("--followed", default="Y"); s.add_argument("--notes")
    s = sub.add_parser("summary"); s.set_defaults(fn=cmd_summary)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
