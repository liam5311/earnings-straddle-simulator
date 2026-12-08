"""Tests for the straddle / strangle / IV-crush calculations in earnings.py."""
from math import pi, sqrt

import numpy as np
import pytest

from earnings import (
    Leg, breakeven_moves, entry_cost, event_std_from_move, ex_earnings_vol, implied_move,
    make_leg, payoff_at_expiry, pnl_attribution, pnl_grid, position_greeks, profit_at_expiry,
    parity_spot, scenario_pnl, straddle, straddle_strangle_breakevens, strangle, term_structure_event,
)
from pricing import bs_call, bs_put

# ---- Hand calculations on market data: the AVGO 310 straddle expiring 2026-12-11, from our
# Yahoo Finance snapshot (data/yahoo_AVGO-options_2026-12-07.csv), at the mid of bid and ask:
#   call 310: bid 16.40, ask 16.60 -> mid 16.50;  put 310: bid 16.95, ask 17.15 -> mid 17.05
#   stock 310.53 (Yahoo, 12:19:28 PM ET), one contract = 100 shares.
# Straddle debit = 16.50 + 17.05 = 33.55 per share = $3,355 per straddle.
# Break-evens = 310 - 33.55 = 276.45 and 310 + 33.55 = 343.55.
# Implied move = 33.55 / 310.53 = 0.10804 (10.80%).
S0, K, C, P = 310.53, 310.0, 16.50, 17.05
R, T0 = 0.04, 4 / 365  # r is an assumption; 4 calendar days from 2026-12-07 to 2026-12-11


def avgo_straddle(contracts=1):
    return straddle(S0, K, C, P, R, T0, contracts=contracts)


def test_snapshot_mids_hand_calc():
    # The mids above, recomputed from the snapshot file itself (the data, not a typed number)
    import pandas as pd
    df = pd.read_csv("data/yahoo_AVGO-options_2026-12-07.csv")
    row = df[(df.expiry == "2026-12-11") & (df.strike == 310)].set_index("kind")
    assert (row.loc["call", "bid"] + row.loc["call", "ask"]) / 2 == pytest.approx(C)
    assert (row.loc["put", "bid"] + row.loc["put", "ask"]) / 2 == pytest.approx(P)


def test_implied_move_hand_calc():
    assert implied_move(C, P, S0) == pytest.approx(0.10804, abs=5e-6)


def test_breakevens_hand_calc():
    assert straddle_strangle_breakevens(K, K, C, P) == pytest.approx((276.45, 343.55), abs=1e-9)


def test_entry_cost_per_contract_hand_calc():
    assert entry_cost(avgo_straddle()) == pytest.approx(3355.0)
    assert entry_cost(avgo_straddle(-2)) == pytest.approx(-6710.0)  # short 2 straddles = credit


def test_payoff_and_profit_hand_calc():
    legs = avgo_straddle()
    # S_T = 330: call pays 20, put pays 0 -> payoff 20/share = $2,000; profit 2000 - 3355 = -1355
    assert payoff_at_expiry(legs, 330) == pytest.approx(2000.0)
    assert profit_at_expiry(legs, 330) == pytest.approx(-1355.0)
    # S_T = 300: put pays 10 -> $1,000; profit -2355
    assert profit_at_expiry(legs, 300) == pytest.approx(-2355.0)
    # Break-evens give zero profit; the worst case is at the strike, losing the whole debit
    assert profit_at_expiry(legs, [276.45, 343.55]) == pytest.approx([0.0, 0.0], abs=1e-9)
    assert profit_at_expiry(legs, K) == pytest.approx(-3355.0)


def test_long_plus_short_is_zero():
    # Identity: a long and a short of the same position net to zero everywhere
    long_, short_ = avgo_straddle(1), avgo_straddle(-1)
    grid = np.linspace(250, 370, 21)
    assert np.allclose(profit_at_expiry(long_ + short_, grid), 0.0)
    assert scenario_pnl(long_ + short_, S0, 0.07, -0.2, 1, R, T0) == pytest.approx(0.0, abs=1e-8)


def test_strangle_breakevens_and_validation():
    # Hand calc with our own round numbers: put 290 @ 8, call 330 @ 9 -> debit 17 -> break-evens 273 and 347
    assert straddle_strangle_breakevens(290, 330, 9, 8) == pytest.approx((273, 347))
    legs = strangle(S0, 290, 330, 9.0, 8.0, R, T0)
    assert profit_at_expiry(legs, [273, 347, 310]) == pytest.approx([0, 0, -1700], abs=1e-9)
    with pytest.raises(ValueError):
        strangle(S0, 330, 290, 9.0, 8.0, R, T0)


def test_no_move_no_vol_change_no_time_is_zero_pnl():
    # Identity: entry IVs are backed out of the premiums, so the model value at entry equals the cost
    assert scenario_pnl(avgo_straddle(), S0, 0.0, 0.0, 0.0, R, T0) == pytest.approx(0.0, abs=1e-4)


def test_scenario_at_expiry_equals_expiry_profit():
    # Two separate code paths must agree: repricing with no time left = payoff - cost
    legs = avgo_straddle()
    for move in (-0.12, -0.03, 0.0, 0.05, 0.15):
        assert scenario_pnl(legs, S0, move, -0.3, T0 * 365, R, T0) == pytest.approx(
            profit_at_expiry(legs, S0 * (1 + move)), abs=1e-9)


def test_breakeven_moves_at_expiry_match_hand_calc():
    legs = avgo_straddle()
    roots = breakeven_moves(legs, S0, 0.0, T0 * 365, R, T0)
    assert roots == pytest.approx([276.45 / 310.53 - 1, 343.55 / 310.53 - 1], abs=1e-9)


def test_iv_crush_raises_the_move_needed():
    # Direction: a lower post-earnings IV makes the straddle worth less, so a bigger move is needed
    legs = avgo_straddle()
    no_crush = breakeven_moves(legs, S0, 0.0, 1, R, T0)
    crush = breakeven_moves(legs, S0, -0.25, 1, R, T0)
    assert crush[0] < no_crush[0] and crush[1] > no_crush[1]


def test_pnl_rises_with_vol_for_long_and_falls_for_short():
    # Direction: long options have positive vega
    grid_long = pnl_grid(avgo_straddle(), S0, [0.0, 0.05], [-0.3, -0.1, 0.0], 1, R, T0)
    assert (np.diff(grid_long.values, axis=0) > 0).all()
    grid_short = pnl_grid(avgo_straddle(-1), S0, [0.0, 0.05], [-0.3, -0.1, 0.0], 1, R, T0)
    assert (np.diff(grid_short.values, axis=0) < 0).all()


def test_directional_call_can_lose_on_a_correct_call():
    # The app's central question. HYPOTHETICAL inputs (not market data): S = 100, K = 100,
    # 7 days to expiry, r = 4%, call priced at IV = 90% (an earnings premium). Hand-checkable
    # with any Black-Scholes calculator (e.g. DerivaGem): the call costs about $5.01. The critic
    # recomputed both prices with a separate Black-Scholes implementation: 5.006 and 3.547.
    S, K, T, r = 100.0, 100.0, 7 / 365, 0.04
    premium = bs_call(S, K, r, 0.90, T)
    leg = make_leg("call", K, premium, S, r, T)
    # Stock rises 3% (the right direction) and IV falls 60 points to 30% the next day:
    # the call is then worth bs_call(103, 100, 4%, 30%, 6/365), about $3.55 < $5.01.
    pnl = scenario_pnl([leg], S, 0.03, -0.60, 1, r, T)
    expected = (bs_call(103, 100, r, 0.30, 6 / 365) - premium) * 100
    assert pnl == pytest.approx(expected, abs=1e-6)
    assert pnl < 0
    # Independent of bs_call (added after the second critic pass): the same two prices by numerical
    # integration of the payoff, and as recomputed by the critic's separate implementation (5.006, 3.547)
    assert premium == pytest.approx(_call_by_integration(S, K, r, 0.90, T), abs=1e-4)
    assert premium == pytest.approx(5.006, abs=0.001)
    assert bs_call(103, 100, r, 0.30, 6 / 365) == pytest.approx(_call_by_integration(103, 100, r, 0.30, 6 / 365), abs=1e-4)
    assert bs_call(103, 100, r, 0.30, 6 / 365) == pytest.approx(3.547, abs=0.001)


def test_attribution_small_move_matches_full_reprice():
    # Another method: for a small move the greek (Taylor) approximation must be close to full repricing
    parts = pnl_attribution(avgo_straddle(), S0, 0.002, -0.005, 0.0, R, T0)
    assert parts["residual"] == pytest.approx(0.0, abs=0.5)  # dollars per contract
    assert parts["full_reprice"] == pytest.approx(scenario_pnl(avgo_straddle(), S0, 0.002, -0.005, 0.0, R, T0))


def test_atm_straddle_is_long_gamma_and_vega_and_short_theta():
    g = position_greeks(straddle(100, 100, bs_call(100, 100, 0, 0.5, 0.1), bs_put(100, 100, 0, 0.5, 0.1), 0, 0.1), 100, 0, 0.1)
    assert g["gamma"] > 0 and g["vega_per_pt"] > 0 and g["theta_per_day"] < 0
    assert abs(g["delta"]) < 20  # roughly delta-neutral: |delta| well under 100 shares


def test_position_greek_units_match_finite_differences():
    # Another method (added after the critic review): bump-and-reprice the whole position.
    # vega_per_pt = $ change for +1 vol point; theta_per_day = $ change for one calendar day.
    legs = avgo_straddle(2)
    g = position_greeks(legs, S0, R, T0)
    v = lambda **kw: E_value(legs, **kw)  # noqa: E731
    assert g["vega_per_pt"] == pytest.approx((v(shift=0.005) - v(shift=-0.005)), rel=1e-3)
    assert g["delta"] == pytest.approx((v(S=S0 + 0.01) - v(S=S0 - 0.01)) / 0.02, rel=1e-4)
    h = 0.001 / 365  # a thousandth of a day, so the check is of the instantaneous rate
    per_day = (v(T=T0 - h) - v(T=T0 + h)) / (2 * h) / 365
    assert g["theta_per_day"] == pytest.approx(per_day, rel=1e-4)


def E_value(legs, S=S0, T=T0, shift=0.0):
    from earnings import position_value
    return position_value(legs, S, R, T, 0.0, shift)


def test_atm_straddle_price_approximates_expected_absolute_move():
    # Another method: E|S_T - S| under the lognormal model by numerical integration, vs. the
    # straddle price (r = 0 so discounting does not matter). They agree within about 1%.
    S, sig, T = 100.0, 0.6, 7 / 365
    straddle_px = bs_call(S, S, 0, sig, T) + bs_put(S, S, 0, sig, T)
    z = np.linspace(-10, 10, 200_001)
    dens = np.exp(-z**2 / 2) / sqrt(2 * pi)
    ST = S * np.exp(-0.5 * sig**2 * T + sig * sqrt(T) * z)
    f = np.abs(ST - S) * dens
    expected_abs = float(np.sum((f[1:] + f[:-1]) / 2 * np.diff(z)))  # trapezoid rule
    assert straddle_px == pytest.approx(expected_abs, rel=1e-6)  # exact for an ATM straddle with r = 0
    assert straddle_px / S == pytest.approx(sig * sqrt(T) * sqrt(2 / pi), rel=0.01)


def test_event_std_from_move_monte_carlo():
    # Another method: for X ~ N(0, s^2), the sample mean of |X| is s * sqrt(2/pi)
    rng = np.random.default_rng(1)
    x = rng.normal(0, 0.08, 1_000_000)
    assert event_std_from_move(np.abs(x).mean()) == pytest.approx(0.08, rel=0.005)


def test_ex_earnings_vol_identity_and_limits():
    iv, T, s = 0.80, 10 / 365, 0.07
    base = ex_earnings_vol(iv, T, s)
    assert base**2 * T + s**2 == pytest.approx(iv**2 * T)   # variance adds up
    assert ex_earnings_vol(iv, T, 0.0) == pytest.approx(iv)  # no event -> no crush
    with pytest.raises(ValueError):
        ex_earnings_vol(0.30, 5 / 365, 0.10)  # event bigger than all the implied variance


def test_term_structure_event_recovers_known_inputs():
    # Another method: build two IVs from a KNOWN base vol (40%) and event std (8%), then the
    # decomposition must return those inputs.  iv_i = sqrt(base^2 + s_E^2 / T_i)
    base, sE, T1, T2 = 0.40, 0.08, 4 / 365, 32 / 365
    iv1, iv2 = sqrt(base**2 + sE**2 / T1), sqrt(base**2 + sE**2 / T2)
    out = term_structure_event(iv1, T1, iv2, T2)
    assert out["base_vol"] == pytest.approx(base, abs=1e-12)
    assert out["event_std"] == pytest.approx(sE, abs=1e-12)
    assert out["event_move"] == pytest.approx(sE * sqrt(2 / pi))
    # consistent with the single-expiry formula once the event size is known
    assert ex_earnings_vol(iv1, T1, out["event_std"]) == pytest.approx(base)


def test_term_structure_event_rejects_inconsistent_inputs():
    with pytest.raises(ValueError):
        term_structure_event(0.5, 10 / 365, 0.6, 5 / 365)  # T1 must be < T2
    with pytest.raises(ValueError):
        term_structure_event(0.30, 7 / 365, 0.50, 30 / 365)  # front IV below normal IV: no event premium
    with pytest.raises(ValueError):
        term_structure_event(2.0, 7 / 365, 0.2, 30 / 365)  # back variance too small


def test_bad_inputs_rejected():
    with pytest.raises(ValueError):
        make_leg("call", 100, 0.0, 100, 0.04, 0.1)
    with pytest.raises(ValueError):
        scenario_pnl(avgo_straddle(), S0, -1.0, 0, 1, R, T0)
    with pytest.raises(ValueError):
        implied_move(1, 1, 0)
    # a premium below intrinsic value cannot be priced
    with pytest.raises(ValueError):
        make_leg("call", 300, 50.0, 400, 0.0, 0.1)


def test_leg_is_immutable():
    leg = Leg("call", 100, 5, 0.5, 1)
    with pytest.raises(Exception):
        leg.qty = 2


def test_parity_spot_recovers_the_stock_price():
    # Identity (put-call parity): price a call and put at a known S, then parity gives S back
    S, K, r, sig, T, q = 309.31, 310.0, 0.04, 1.3, 4 / 365, 0.01
    c, p = bs_call(S, K, r, sig, T, q), bs_put(S, K, r, sig, T, q)
    assert parity_spot(c, p, K, r, T, q) == pytest.approx(S, abs=1e-9)
    # Hand calc with the AVGO snapshot mids (2026-12-07): c = 16.50, p = 17.05, K = 310, r = 4%, 4 days:
    # S = 16.50 - 17.05 + 310 e^(-0.04 x 4/365) = -0.55 + 309.864 = 309.31
    assert parity_spot(16.50, 17.05, 310, 0.04, 4 / 365) == pytest.approx(309.31, abs=0.005)


def _call_by_integration(S, K, r, sigma, T):
    # Another method (no Black-Scholes formula): discounted expected payoff under the risk-neutral
    # lognormal distribution, integrated numerically over the standard normal with the trapezoid rule.
    z = np.linspace(-12, 12, 400_001)
    dens = np.exp(-z**2 / 2) / sqrt(2 * pi)
    ST = S * np.exp((r - 0.5 * sigma**2) * T + sigma * sqrt(T) * z)
    f = np.maximum(ST - K, 0.0) * dens
    return float(np.exp(-r * T) * np.sum((f[1:] + f[:-1]) / 2 * np.diff(z)))


def test_tab4_example_matches_numerical_integration():
    # The app's central example (tab 4, AVGO snapshot, defaults): buy the 2026-12-11 310 call at the
    # $16.50 mid with S = 310.53 and 4 days left; AVGO +3.6%, IV -83 vol points, valued 3 days later.
    # Added after the examiner practice: the value after the crush now has an expected number that
    # does not come from our Black-Scholes code.
    leg = make_leg("call", K, C, S0, R, T0)
    # 1) the entry IV the app backs out really reproduces the $16.50 market price
    assert _call_by_integration(S0, K, R, leg.iv, T0) == pytest.approx(C, abs=1e-4)
    # 2) the call's value in the scenario, and the P&L per contract (x 100 shares)
    after = _call_by_integration(S0 * 1.036, K, R, leg.iv - 0.83, T0 - 3 / 365)
    assert after == pytest.approx(11.8706, abs=1e-3)  # about $11.87 per share
    assert scenario_pnl([leg], S0, 0.036, -0.83, 3, R, T0) == pytest.approx((after - C) * 100, abs=0.05)
    assert (after - C) * 100 == pytest.approx(-463, abs=0.5)  # the -$463 in the demo
