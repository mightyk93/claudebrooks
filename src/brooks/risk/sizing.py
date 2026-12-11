"""Deterministic position sizing. Rulebook §5. Claude never sizes positions."""
from __future__ import annotations

import math


def risk_budget(p: dict, consec_losses: int, dist_to_floor: float) -> float:
    s = p["sizing"]
    risk = float(s["default_risk"])
    if consec_losses >= s["loss_streak_halve"]:
        risk /= 2.0
    return max(0.0, min(risk, s["max_frac_of_floor_dist"] * dist_to_floor))


def contracts(p: dict, risk_dollars: float, stop_pts: float, max_contracts: int | None = None) -> int:
    """floor(risk $ / ((stop pts + slippage pts) × $/pt)). 0 = skip trade."""
    if stop_pts <= 0 or risk_dollars <= 0:
        return 0
    per = (stop_pts + p["sizing"]["slippage_pts"]) * p["instrument"]["point_value"]
    n = math.floor(risk_dollars / per + 1e-9)
    cap = max_contracts if max_contracts is not None else p["mffu_pro50k"]["max_micros_eval"]
    return max(0, min(n, cap))
