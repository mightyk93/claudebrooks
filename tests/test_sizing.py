from brooks.risk.sizing import Sizer, contracts, loss_per_contract, recovery_contracts, risk_budget


def test_loss_per_contract_all_in(params):
    # (20 + 0.5) * $2 + $1.20
    assert loss_per_contract(params, 20.0) == 42.2


def test_contracts_formula_and_cap(params):
    assert contracts(params, 150, 20.0) == 3          # 150 / 42.2 = 3.55 -> 3
    assert contracts(params, 150, 30.0) == 2          # 150 / 62.2 = 2.41 -> 2
    assert contracts(params, 150, 2.0) == 3           # capped at max 3 MNQ
    assert contracts(params, 150, 80.0) == 0          # one contract over budget -> skip


def test_budget_is_min_of_cap_and_floor_over_12(params):
    assert risk_budget(params, 0, 2000) == 150        # 2000/12 = 166 -> capped 150
    assert risk_budget(params, 0, 600) == 50          # 600/12
    assert risk_budget(params, 3, 2000) == 75         # halved after 3 losses


def test_twelve_straight_losses_never_breach(params):
    dist, sizer = 2000.0, Sizer(params, "normal")
    for _ in range(12):
        n = sizer.size(10.0, dist)
        loss = n * loss_per_contract(params, 10.0)
        dist -= loss
        sizer.update(-loss)
    assert dist > 0


def test_recovery_ladder_sequence(params):
    # constant 20 pt stop at 3R: win/contract = 118.8, loss/contract = 42.2
    sizer, dist, seq = Sizer(params, "recovery"), 1e9, []
    for _ in range(9):
        n = sizer.size(20.0, dist); seq.append(n)
        sizer.update(-n * loss_per_contract(params, 20.0))
    assert seq[0] == 1 and seq == sorted(seq) and seq[-1] <= 30
    assert seq[:7] == [1, 2, 3, 4, 5, 7, 9]          # costs make each step a bit bigger than the 1:3 math


def test_recovery_respects_floor_and_resets(params):
    assert recovery_contracts(params, 5000, 20.0, 300) == 5      # (300 - 50) / 42.2 = 5.9 -> 5
    assert recovery_contracts(params, 5000, 20.0, 60) == 0       # cannot afford one loss -> skip
    s = Sizer(params, "recovery"); s.update(-500); s.update(+600)
    assert s.deficit == 0 and s.size(20.0, 2000) == 1


def test_skipped_setup_resets_halving(params):
    from brooks.risk.sizing import Sizer
    z = Sizer(params)
    for _ in range(3):
        z.update(-100.0)
    assert z.size(60.0, 2000) == 0          # halved $75 budget cannot afford a 60-pt stop
    z.shadow(+300.0)                         # the skipped setup would have won
    assert z.size(60.0, 2000) == 1           # back to the full $150 budget
    z2 = Sizer(params)
    for _ in range(3):
        z2.update(-100.0)
    z2.shadow(-120.0)
    assert z2.size(60.0, 2000) == 0          # a would-be loss keeps it halved
