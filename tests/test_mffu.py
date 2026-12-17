import copy

from brooks.risk.mffu import Trade, monte_carlo, simulate_eval


def test_pass_with_steady_winners(params):
    # 20 pt stop -> 3 MNQ; +60 pts per win = +$356 a day; 9 days to $3,000 within consistency
    trades = [Trade(d, 60.0, 20.0, 2.0) for d in range(15)]
    r = simulate_eval(trades, params)
    assert r["status"] == "pass" and r["day"] >= 2


def test_intraday_breach(params):
    trades = [Trade(0, 5.0, 10.0, 500.0)]   # 3 MNQ x 500 pts adverse = $3,000 > $2,000
    assert simulate_eval(trades, params)["status"] == "fail"


def test_steady_losses_never_breach_with_normal_sizing(params):
    trades = [Trade(d, -10.5, 10.0, 10.5) for d in range(60)]
    r = simulate_eval(trades, params)
    assert r["status"] == "timeout" and r["balance"] > 48_000


def test_consistency_needs_more_days(params):
    q = copy.deepcopy(params); q["mffu_pro50k"]["day_profit_stop_usd"] = 1e9
    trades = [Trade(0, 400.0, 10.0, 1.0)] * 3 + [Trade(1, 1.0, 10.0, 1.0)]
    assert simulate_eval(trades, q, max_days=5)["status"] == "timeout"


def test_recovery_mode_can_blow_up(params):
    trades = [Trade(d, -20.5, 20.0, 20.5) for d in range(40)]
    r = simulate_eval(trades, params, mode="recovery")
    assert r["balance"] < 50_000


def test_monte_carlo_block_bootstrap(params):
    days = [[Trade(0, 60.0, 20.0, 5.0)], [Trade(0, -20.5, 20.0, 20.5)], [], [Trade(0, -20.5, 20.0, 20.5)]]
    r = monte_carlo(days, params, n_paths=200)
    assert abs(r["pass"] + r["fail"] + r["timeout"] - 1) < 1e-9
    assert r["block_days"] == params["monte_carlo"]["block_days"]
    if r["pass"]:
        assert r["median_days_to_pass"] >= 2 and sum(r["days_to_pass"]) == round(r["pass"] * 200)


def test_monte_carlo_empty(params):
    assert monte_carlo([[], []], params, n_paths=10)["timeout"] == 1.0
