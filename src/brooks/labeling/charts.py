"""Chart snapshot per setup for hand-checking and labeling (P1/P2)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from brooks.detectors.common import Setup  # noqa: E402

UP, DOWN = "#2a9d8f", "#e76f51"


def plot_setup(f: pd.DataFrame, s: Setup, p: dict, path: Path, before: int = 60, after: int = 0) -> Path:
    """after=0 (default) hides bars after the signal so grades are not biased by the outcome."""
    i = s.signal_idx
    a, b = max(0, i - before), min(len(f), i + after + 1)
    w = f.iloc[a:b]
    x = range(len(w))
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=110)
    for xi, (_, r) in zip(x, w.iterrows()):
        c = UP if r.close >= r.open else DOWN
        ax.vlines(xi, r.low, r.high, color=c, lw=1)
        ax.add_patch(plt.Rectangle((xi - 0.35, min(r.open, r.close)), 0.7, max(abs(r.close - r.open), 0.05),
                                   color=c, ec=c))
    ax.plot(x, w["ema"], color="#457b9d", lw=1.2, label="EMA20")
    si = i - a
    ax.axvspan(si - 0.5, si + 0.5, color="#ffd166", alpha=0.35, label="signal bar")
    if b - a > si + 1:
        ax.axvline(si + 0.5, color="grey", lw=0.6, ls=":")
    tgt = s.entry + s.direction * p["orders"]["target_r"] * s.risk_pts
    span = (si - 3, min(len(w) - 1, si + after))
    ax.hlines(s.entry, *span, color="black", ls="--", lw=1, label=f"entry {s.entry:.2f}")
    ax.hlines(s.stop, *span, color=DOWN, ls="--", lw=1, label=f"stop {s.stop:.2f}")
    ax.hlines(tgt, *span, color=UP, ls="--", lw=1, label=f"3R {tgt:.2f}")
    inf = s.info
    for k in ("push1_px", "push2_px", "push3_px", "leg_extreme_px", "bo_start_px", "pullback_extreme_px", "ref_px"):
        if k in inf:
            ax.axhline(inf[k], color="#6c757d", lw=0.7, ls="-.")
            ax.text(0, inf[k], f" {k.replace('_px', '')}", va="bottom", fontsize=7, color="#6c757d")
    for k in ("breakout_idx", "push3_idx", "break_idx"):
        if k in inf and a <= inf[k] < b:
            ax.annotate(k.replace("_idx", ""), (inf[k] - a, w["low"].iloc[inf[k] - a]), xytext=(0, -18),
                        textcoords="offset points", ha="center", fontsize=7, arrowprops=dict(arrowstyle="->", lw=0.6))
    ticks = list(range(0, len(w), 12))
    ax.set_xticks(ticks, [w["et"].iloc[t].strftime("%H:%M") for t in ticks])
    side = "LONG" if s.direction == 1 else "SHORT"
    et = f["et"].iloc[i]
    ax.set_title(f"{s.setup} {side} | {et:%Y-%m-%d %H:%M} ET signal bar | regime {s.regime}, HTF {int(s.htf_bias):+d} | "
                 f"risk {s.risk_pts:.2f} pts ({s.risk_pts / s.atr:.2f} ATR)", fontsize=9)
    ax.legend(loc="upper left", fontsize=7, ncol=3)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path
