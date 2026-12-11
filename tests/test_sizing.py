from brooks.risk.sizing import contracts, risk_budget


def test_contracts_formula(params):
    # $125 / ((10 + 0.5) * 2) = 5.95 -> 5
    assert contracts(params, 125, 10.0) == 5
    # $125 / ((62 + 0.5) * 2) = 1.0 -> 1
    assert contracts(params, 125, 62.0) == 1
    # one contract exceeds budget -> skip
    assert contracts(params, 125, 70.0) == 0


def test_contracts_capped(params):
    assert contracts(params, 10_000, 1.0) == params["mffu_pro50k"]["max_micros_eval"]


def test_risk_halves_after_streak(params):
    assert risk_budget(params, 0, 2000) == 125
    assert risk_budget(params, 3, 2000) == 62.5


def test_risk_capped_by_floor_distance(params):
    # 15% of $500 = $75
    assert risk_budget(params, 0, 500) == 75
    assert risk_budget(params, 0, 0) == 0
