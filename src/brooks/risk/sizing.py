"""Deterministic position sizing. Rulebook §5. Claude never sizes positions.

Normal sizing (every strategy, evaluation and funded):
  all-in risk budget = min(max_risk_all_in, distance to floor / survive_losses), halved after
  loss_streak_halve straight losses; contracts = floor(budget / all-in loss per contract),
  capped at sizing.max_contracts (3). All-in loss per contract = (stop + slippage) x $/pt + commission.
  A setup skipped at 0 contracts still updates the loss streak with its 1-contract result (v0.13.4).

Recovery martingale (evaluation backtest only, rulebook §5b):
  next size = smallest n whose win at target repays the open deficit plus one 1-contract win,
  capped at martingale.max_contracts (30) and so that a full stop-out leaves floor_buffer_usd
  above the floor. No halving, no $ cap. The deficit resets once it is repaid.
"""
from __future__ import annotations

import math


def loss_per_contract(p: dict, stop_pts: float) -> float:
    """All-in $ lost per contract if the stop is hit (stop + slippage pts, plus round-turn commission)."""
    return (stop_pts + p["sizing"]["slippage_pts"]) * p["instrument"]["point_value"] + p["costs"]["commission_rt"]


def win_per_contract(p: dict, stop_pts: float, target_r: float | None = None) -> float:
    r = p["orders"]["target_r"] if target_r is None else target_r
    return r * stop_pts * p["instrument"]["point_value"] - p["costs"]["commission_rt"]


def risk_budget(p: dict, consec_losses: int, dist_to_floor: float) -> float:
    s = p["sizing"]
    risk = min(float(s["max_risk_all_in"]), max(0.0, dist_to_floor) / s["survive_losses"])
    if consec_losses >= s["loss_streak_halve"]:
        risk /= 2.0
    return max(0.0, risk)


def contracts(p: dict, risk_dollars: float, stop_pts: float, max_contracts: int | None = None) -> int:
    """floor(all-in risk $ / all-in loss per contract), capped. 0 = skip trade."""
    if stop_pts <= 0 or risk_dollars <= 0:
        return 0
    n = math.floor(risk_dollars / loss_per_contract(p, stop_pts) + 1e-9)
    cap = p["sizing"]["max_contracts"] if max_contracts is None else max_contracts
    return max(0, min(n, cap))


def recovery_contracts(p: dict, deficit: float, stop_pts: float, dist_to_floor: float) -> int:
    """Recovery martingale size (evaluation backtest only). 0 = skip trade."""
    m = p["martingale"]
    if stop_pts <= 0:
        return 0
    win1, loss1 = win_per_contract(p, stop_pts), loss_per_contract(p, stop_pts)
    if win1 <= 0:
        return 0
    need = math.ceil((max(0.0, deficit) + win1) / win1 - 1e-9)
    safe = math.floor((dist_to_floor - m["floor_buffer_usd"]) / loss1 + 1e-9)
    return max(0, min(need, m["max_contracts"], safe))


class Sizer:
    """Walks trades in order and returns contracts per trade. mode: 'normal' or 'recovery'."""

    def __init__(self, p: dict, mode: str = "normal"):
        self.fixed = int(mode[5:]) if mode.startswith("fixed") and mode[5:].isdigit() else None
        if mode not in ("normal", "recovery") and self.fixed is None:
            raise ValueError(mode)
        self.p, self.mode, self.consec, self.deficit = p, mode, 0, 0.0

    def size(self, stop_pts: float, dist_to_floor: float) -> int:
        if self.fixed is not None:      # "fixedN": N contracts every trade (report table only; ignores the $ budget)
            return self.fixed
        if self.mode == "recovery":
            return recovery_contracts(self.p, self.deficit, stop_pts, dist_to_floor)
        return contracts(self.p, risk_budget(self.p, self.consec, dist_to_floor), stop_pts)

    def shadow(self, pnl_usd_1c: float) -> None:
        """v0.13.4: a setup skipped at 0 contracts still counts for the loss streak (normal sizing), using its
        1-contract result. Without this a halved budget that sizes 0 could never see a win and stayed halved."""
        if self.mode == "normal":
            self.consec = self.consec + 1 if pnl_usd_1c < 0 else 0

    def update(self, pnl_usd: float) -> None:
        self.consec = self.consec + 1 if pnl_usd < 0 else 0
        self.deficit = max(0.0, self.deficit - pnl_usd)
