from brooks.risk.mffu import Trade, monte_carlo, simulate_eval


def test_pass_with_steady_winners(params):
    # 10 pt stop -> 5 contracts at $125; +30 pts = +$300 - $6 comm per contract set
    trades = [Trade(d, 30.0, 10.0, 2.0) for d in range(12)]
    r = simulate_eval(trades, params)
    assert r["status"] == "pass"


def test_fail_on_losses(params):
    # A gap-through loss (MAE far beyond stop) breaches the floor intraday
    trades = [Trade(d, -10.5, 10.0, 250.0) for d in range(60)]
    assert simulate_eval(trades, params)["status"] == "fail"


def test_floor_scaling_slows_bleed(params):
    # 15%-of-floor-distance sizing shrinks risk as losses mount: no pass, deep drawdown
    trades = [Trade(d, -10.5, 10.0, 10.5) for d in range(60)]
    r = simulate_eval(trades, params)
    assert r["status"] != "pass" and r["balance"] < 48_600


def test_consistency_blocks_one_big_day(params):
    # One huge day then nothing: target hit but best day > 50% of profit -> not passed
    trades = [Trade(0, 400.0, 10.0, 1.0), Trade(1, 1.0, 10.0, 1.0)]
    assert simulate_eval(trades, params, max_days=5)["status"] == "timeout"


def test_intraday_breach(params):
    # MAE larger than distance to floor fails even if the trade closes green
    trades = [Trade(0, 5.0, 10.0, 500.0)]
    assert simulate_eval(trades, params)["status"] == "fail"


def test_monte_carlo_no_edge_rarely_passes(params):
    coin = [Trade(0, 30.0, 10.0, 10.0), Trade(0, -10.5, 10.0, 10.5),
            Trade(0, -10.5, 10.0, 10.5), Trade(0, -10.5, 10.0, 10.5)]  # 25% @ 1:3 = no edge
    r = monte_carlo(coin, params, n_paths=300, trades_per_day=1.5)
    assert abs(sum(r.values()) - 1) < 1e-9
    assert r["pass"] < 0.5
