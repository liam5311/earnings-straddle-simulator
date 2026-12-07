"""Tests check our numbers against values we verified independently.

Each test names its reference in a comment: a worked example, a hand calculation, another
method (finite differences, Monte Carlo) or an identity (put-call parity).
"""
from math import exp, sqrt

import numpy as np
import pytest

from pricing import bs_call, bs_greeks, bs_price, bs_put, implied_vol

# Hull, Options, Futures, and Other Derivatives (11th ed.), Ch. 15 worked example
# (kept from the course template): S0 = 42, K = 40, r = 10%, sigma = 20%, T = 0.5 -> c = 4.76, p = 0.81
S, K, R, SIGMA, T = 42.0, 40.0, 0.10, 0.20, 0.5


def test_call_matches_hull_example():
    assert bs_call(S, K, R, SIGMA, T) == pytest.approx(4.76, abs=0.005)


def test_put_matches_hull_example():
    assert bs_put(S, K, R, SIGMA, T) == pytest.approx(0.81, abs=0.005)


def test_put_call_parity():
    # Identity: c - p = S - K e^(-rT) for European options on a non-dividend stock
    lhs = bs_call(S, K, R, SIGMA, T) - bs_put(S, K, R, SIGMA, T)
    assert lhs == pytest.approx(S - K * exp(-R * T), abs=1e-9)


def test_put_call_parity_with_dividend_yield():
    # Identity: c - p = S e^(-qT) - K e^(-rT)
    q = 0.03
    lhs = bs_call(S, K, R, SIGMA, T, q) - bs_put(S, K, R, SIGMA, T, q)
    assert lhs == pytest.approx(S * exp(-q * T) - K * exp(-R * T), abs=1e-9)


def test_rejects_bad_inputs():
    with pytest.raises(ValueError):
        bs_call(S, K, R, -0.2, T)
    with pytest.raises(ValueError):
        bs_price("straddle", S, K, R, SIGMA, T)


def test_price_at_expiry_is_payoff():
    # Limit: with no time left, an option is worth its intrinsic value
    assert bs_price("call", 45, 40, R, SIGMA, 0) == 5
    assert bs_price("put", 45, 40, R, SIGMA, 0) == 0


def test_call_matches_monte_carlo():
    # Another method: simulate S_T under the risk-neutral lognormal model and discount the mean payoff.
    rng = np.random.default_rng(8615)
    z = rng.standard_normal(1_000_000)
    ST = S * np.exp((R - 0.5 * SIGMA**2) * T + SIGMA * sqrt(T) * z)
    disc = np.exp(-R * T) * np.maximum(ST - K, 0)
    mc, se = disc.mean(), disc.std() / sqrt(z.size)
    assert bs_call(S, K, R, SIGMA, T) == pytest.approx(mc, abs=4 * se)


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("q", [0.0, 0.02])
def test_greeks_match_finite_differences(kind, q):
    # Another method: bump-and-reprice central differences of the (separately verified) price.
    s, k, r, sig, t = 100.0, 105.0, 0.04, 0.45, 30 / 365
    g = bs_greeks(kind, s, k, r, sig, t, q)
    p = lambda S_=s, sig_=sig, t_=t: bs_price(kind, S_, k, r, sig_, t_, q)  # noqa: E731
    h, hv, ht = 0.01, 1e-4, 1e-6
    assert g["delta"] == pytest.approx((p(S_=s + h) - p(S_=s - h)) / (2 * h), abs=1e-6)
    assert g["gamma"] == pytest.approx((p(S_=s + h) - 2 * p() + p(S_=s - h)) / h**2, abs=1e-4)
    assert g["vega"] == pytest.approx((p(sig_=sig + hv) - p(sig_=sig - hv)) / (2 * hv), abs=1e-4)
    # theta: value change as time to expiry falls, so the sign flips relative to d/dT
    assert g["theta"] == pytest.approx(-(p(t_=t + ht) - p(t_=t - ht)) / (2 * ht), rel=1e-4)


def test_call_and_put_have_same_gamma_and_vega():
    # Identity: from put-call parity, call and put on the same strike share gamma and vega
    c = bs_greeks("call", 100, 100, 0.05, 0.3, 0.1)
    p = bs_greeks("put", 100, 100, 0.05, 0.3, 0.1)
    assert c["gamma"] == pytest.approx(p["gamma"])
    assert c["vega"] == pytest.approx(p["vega"])
    assert c["delta"] - p["delta"] == pytest.approx(1.0)  # q = 0


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("sigma", [0.15, 0.6, 1.5])
def test_implied_vol_recovers_sigma(kind, sigma):
    # Consistency: price at a known sigma with the closed form, then the bisection solver must return it
    price = bs_price(kind, 100, 95, 0.05, sigma, 10 / 365)
    assert implied_vol(price, kind, 100, 95, 0.05, 10 / 365) == pytest.approx(sigma, abs=1e-6)


def test_implied_vol_rejects_price_below_intrinsic():
    # No-arbitrage bound: a call worth less than S - K e^(-rT) has no implied volatility
    with pytest.raises(ValueError):
        implied_vol(4.0, "call", 110, 105, 0.0, 0.1)
    with pytest.raises(ValueError):
        implied_vol(0.0, "put", 100, 100, 0.0, 0.1)
