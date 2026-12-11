"""Alert card (P7). Deterministic numbers only; Claude's critique is appended as text.

Claude must NOT size, set stops or place orders. The LLM critique (not built yet)
will pin model + temperature and log prompt/response to logs/llm/.
"""
from __future__ import annotations

from brooks.detectors.common import Setup
from brooks.risk.sizing import contracts, risk_budget


def alert_card(s: Setup, p: dict, consec_losses: int, dist_to_floor: float, critique: str | None = None) -> str:
    risk = risk_budget(p, consec_losses, dist_to_floor)
    n = contracts(p, risk, s.risk_pts)
    pv = p["instrument"]["point_value"]
    tgt = s.entry + s.direction * p["orders"]["target_r"] * s.risk_pts
    side = "LONG" if s.direction == 1 else "SHORT"
    lines = [
        f"[{s.setup}] {side} MNQ  ({s.signal_ts:%Y-%m-%d %H:%M} UTC signal bar)",
        f"Entry stop {s.entry:.2f} | Stop {s.stop:.2f} ({s.risk_pts:.2f} pts) | Target {tgt:.2f} (3R)",
        f"Contracts {n} | $ risk {n * (s.risk_pts + p['sizing']['slippage_pts']) * pv:.0f} | Distance to floor ${dist_to_floor:,.0f}",
        f"Context: {s.regime}, HTF bias {int(s.htf_bias):+d}",
    ]
    if n == 0:
        lines.append("SKIP: 1 contract exceeds risk budget.")
    if critique:
        lines.append(f"Claude critique: {critique}")
    lines.append("You place the order manually.")
    return "\n".join(lines)
