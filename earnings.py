"""Earnings option strategies: straddles, strangles and single options around an earnings date.

Formulas only, no Streamlit code. Units follow pricing.py:
- Prices and strikes in $ per share; position values in $ for the whole position
  (per share x contract multiplier x number of contracts).
- Volatility as an annual decimal; a vol "shift" of -0.30 means minus 30 vol points.
- Stock moves as decimals (0.05 = +5%).
- Time in years; days are calendar days and converted with /365.

Sign convention: `qty` is the signed number of contracts (+1 long, -1 short). The position's
entry cost is positive when we pay (a debit) and negative when we receive premium (a credit).
P&L = value now - entry cost, so a positive P&L is a gain for the position's owner.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import pi, sqrt

import numpy as np
import pandas as pd

from pricing import CALL, PUT, bs_greeks, bs_price, implied_vol

MULTIPLIER = 100  # shares per standard US equity option contract
MIN_VOL = 0.01    # floor for volatility after a shift (1%), so an extreme crush stays priceable


@dataclass(frozen=True)
class Leg:
    """One option position. premium = price paid or received per share at entry ($)."""
    kind: str        # "call" or "put"
    strike: float    # $ per share
    premium: float   # $ per share, entry price (we use the mid of bid and ask)
    iv: float        # implied volatility at entry, annual decimal, backed out of `premium`
    qty: int = 1     # signed contracts: +1 long, -1 short


def make_leg(kind: str, strike: float, premium: float, S: float, r: float, T: float,
             q: float = 0.0, qty: int = 1) -> Leg:
    """Build a leg from a market price: backs out the implied volatility from the premium."""
    if premium <= 0:
        raise ValueError(f"{kind} premium must be positive")
    iv = implied_vol(premium, kind, S, strike, r, T, q)
    return Leg(kind, strike, premium, iv, qty)


def straddle(S: float, K: float, call_px: float, put_px: float, r: float, T: float,
             q: float = 0.0, contracts: int = 1) -> list[Leg]:
    """Long straddle (contracts > 0) or short straddle (contracts < 0): a call and a put at the same strike K."""
    return [make_leg(CALL, K, call_px, S, r, T, q, contracts),
            make_leg(PUT, K, put_px, S, r, T, q, contracts)]


def strangle(S: float, K_put: float, K_call: float, call_px: float, put_px: float, r: float,
             T: float, q: float = 0.0, contracts: int = 1) -> list[Leg]:
    """Long (contracts > 0) or short (contracts < 0) strangle: an OTM put at K_put and an OTM call at K_call > K_put."""
    if not K_put < K_call:
        raise ValueError("a strangle needs the put strike below the call strike")
    return [make_leg(CALL, K_call, call_px, S, r, T, q, contracts),
            make_leg(PUT, K_put, put_px, S, r, T, q, contracts)]


# ---------------------------------------------------------------- the implied move ----------

def implied_move(call_px: float, put_px: float, S: float) -> float:
    """Straddle-implied move to expiration, as a decimal of the stock price: (call + put) / S.

    Use the at-the-money straddle in the first expiration after the earnings date. The straddle
    price is what the market charges to own a move in either direction, so it is approximately
    the market's expected absolute move to expiration (about 0.8 x sigma x sqrt(T) x S; exactly
    E|S_T - S| when r = 0 and K = S). It includes ordinary movement as well as the earnings jump;
    `term_structure_event` separates the two.
    """
    if S <= 0 or call_px < 0 or put_px < 0:
        raise ValueError("S must be positive and prices non-negative")
    return (call_px + put_px) / S


def parity_spot(call_px: float, put_px: float, K: float, r: float, T: float, q: float = 0.0) -> float:
    """Stock price implied by put-call parity from a call and a put on the same strike and expiry.

    c - p = S e^(-qT) - K e^(-rT)  ->  S = (c - p + K e^(-rT)) e^(qT).
    Useful when the option quotes are delayed relative to the stock price (Yahoo: 15 minutes),
    because it puts the stock price on the same clock as the options. European approximation.
    """
    from math import exp
    if T <= 0 or K <= 0:
        raise ValueError("T and K must be positive")
    return (call_px - put_px + K * exp(-r * T)) * exp(q * T)


def event_std_from_move(move: float) -> float:
    """Convert an expected absolute move into a standard deviation, assuming a normal move.

    For X ~ N(0, s^2), E|X| = s * sqrt(2/pi), so s = E|X| * sqrt(pi/2) (about 1.2533 x).
    """
    return move * sqrt(pi / 2)


def ex_earnings_vol(iv_pre: float, T: float, event_std: float) -> float:
    """Volatility left after the earnings event is removed (a model estimate of post-earnings IV).

    Variance adds up: iv_pre^2 * T = sigma_base^2 * T + event_std^2, where event_std is the
    standard deviation of the one-day earnings move (decimal) and T is years to expiry.
    Solves for sigma_base. Raises ValueError if the event uses up all the variance.
    """
    if T <= 0 or iv_pre <= 0 or event_std < 0:
        raise ValueError("T and iv_pre must be positive, event_std non-negative")
    base_var = iv_pre**2 - event_std**2 / T
    if base_var <= 0:
        raise ValueError("the earnings move accounts for all of the implied variance")
    return sqrt(base_var)


def term_structure_event(iv1: float, T1: float, iv2: float, T2: float) -> dict:
    """Split implied variance into 'normal' volatility and the earnings jump, using two expirations.

    Both expirations are after the earnings date, so both contain the same one-off event variance:
        iv1^2 * T1 = base^2 * T1 + s_E^2      (first expiration after earnings)
        iv2^2 * T2 = base^2 * T2 + s_E^2      (a later expiration)
    Subtracting: base^2 = (iv2^2 T2 - iv1^2 T1) / (T2 - T1), then s_E^2 = (iv1^2 - base^2) * T1.
    Assumes the normal (non-event) volatility is the same in both periods.

    Returns base_vol (annual decimal; the model's post-earnings IV), event_std (decimal standard
    deviation of the earnings-day move) and event_move = event_std * sqrt(2/pi), the expected
    absolute earnings-day move.
    """
    if not (0 < T1 < T2) or iv1 <= 0 or iv2 <= 0:
        raise ValueError("need 0 < T1 < T2 and positive implied vols")
    base_var = (iv2**2 * T2 - iv1**2 * T1) / (T2 - T1)
    if base_var <= 0:
        raise ValueError("the later expiration's variance is too low: no positive normal volatility")
    event_var = (iv1**2 - base_var) * T1
    if event_var < 0:
        raise ValueError("the earliest expiration's IV is below the normal IV: no earnings premium")
    event_std = sqrt(event_var)
    return {"base_vol": sqrt(base_var), "event_std": event_std, "event_move": event_std * sqrt(2 / pi)}


# ---------------------------------------------------------------- at expiration ------------

def entry_cost(legs: list[Leg], multiplier: int = MULTIPLIER) -> float:
    """$ paid for the position (positive = debit, negative = credit received)."""
    return sum(leg.qty * leg.premium * multiplier for leg in legs)


def payoff_at_expiry(legs: list[Leg], S_T, multiplier: int = MULTIPLIER):
    """$ payoff of the position at expiration for stock price(s) S_T (number or numpy array)."""
    S_T = np.asarray(S_T, dtype=float)
    total = np.zeros_like(S_T)
    for leg in legs:
        intrinsic = np.maximum(S_T - leg.strike, 0.0) if leg.kind == CALL else np.maximum(leg.strike - S_T, 0.0)
        total = total + leg.qty * intrinsic * multiplier
    return total if total.ndim else float(total)


def profit_at_expiry(legs: list[Leg], S_T, multiplier: int = MULTIPLIER):
    """$ profit at expiration = payoff - entry cost."""
    return payoff_at_expiry(legs, S_T, multiplier) - entry_cost(legs, multiplier)


def straddle_strangle_breakevens(K_put: float, K_call: float, call_px: float, put_px: float) -> tuple[float, float]:
    """Expiry break-even stock prices of a long straddle (K_put = K_call) or strangle, per share.

    Lower = K_put - (call + put); upper = K_call + (call + put). A short position has the same
    break-evens with the profit and loss regions swapped.
    """
    debit = call_px + put_px
    return K_put - debit, K_call + debit


# ---------------------------------------------------------------- before expiration --------

def position_value(legs: list[Leg], S: float, r: float, T: float, q: float = 0.0,
                   vol_shift: float = 0.0, multiplier: int = MULTIPLIER) -> float:
    """$ model value of the position with stock at S, T years left, each leg's IV shifted by vol_shift."""
    total = 0.0
    for leg in legs:
        sigma = max(leg.iv + vol_shift, MIN_VOL)
        total += leg.qty * bs_price(leg.kind, S, leg.strike, r, sigma, T, q) * multiplier
    return total


def scenario_pnl(legs: list[Leg], S0: float, move: float, vol_shift: float, days: float,
                 r: float, T0: float, q: float = 0.0, multiplier: int = MULTIPLIER) -> float:
    """$ P&L if the stock moves by `move` (decimal), IV shifts by `vol_shift` and `days` pass.

    The position is bought at the entry premiums. If days >= days to expiry, legs are valued at
    their expiration payoff.
    """
    if S0 <= 0:
        raise ValueError("S0 must be positive")
    if move <= -1:
        raise ValueError("a move of -100% or less is not possible")
    T1 = T0 - days / 365.0
    value = position_value(legs, S0 * (1 + move), r, T1, q, vol_shift, multiplier)
    return value - entry_cost(legs, multiplier)


def pnl_grid(legs: list[Leg], S0: float, moves, vol_shifts, days: float, r: float, T0: float,
             q: float = 0.0, multiplier: int = MULTIPLIER) -> pd.DataFrame:
    """Table of $ P&L: rows = IV shift (decimal), columns = stock move (decimal)."""
    data = [[scenario_pnl(legs, S0, m, v, days, r, T0, q, multiplier) for m in moves] for v in vol_shifts]
    return pd.DataFrame(data, index=pd.Index(list(vol_shifts), name="vol_shift"),
                        columns=pd.Index(list(moves), name="move"))


def breakeven_moves(legs: list[Leg], S0: float, vol_shift: float, days: float, r: float, T0: float,
                    q: float = 0.0, lo: float = -0.6, hi: float = 0.6, n: int = 1201) -> list[float]:
    """Stock moves (decimals, between lo and hi) at which scenario P&L is exactly zero.

    Scans a grid for sign changes, then refines each one by bisection.
    """
    f = lambda m: scenario_pnl(legs, S0, m, vol_shift, days, r, T0, q)  # noqa: E731
    grid = np.linspace(lo, hi, n)
    vals = [f(m) for m in grid]
    roots = []
    for a, b, fa, fb in zip(grid[:-1], grid[1:], vals[:-1], vals[1:]):
        if fa == 0:
            roots.append(float(a))
        elif fa * fb < 0:
            for _ in range(60):
                mid = 0.5 * (a + b)
                fm = f(mid)
                if fa * fm <= 0:
                    b, fb = mid, fm
                else:
                    a, fa = mid, fm
            roots.append(0.5 * (a + b))
    return roots


def position_greeks(legs: list[Leg], S: float, r: float, T: float, q: float = 0.0,
                    multiplier: int = MULTIPLIER) -> dict:
    """Greeks of the whole position in $: delta per $1 stock move, gamma per $1,
    vega per 1 vol point (0.01), theta per calendar day."""
    out = {"delta": 0.0, "gamma": 0.0, "vega_per_pt": 0.0, "theta_per_day": 0.0}
    for leg in legs:
        g = bs_greeks(leg.kind, S, leg.strike, r, leg.iv, T, q)
        scale = leg.qty * multiplier
        out["delta"] += scale * g["delta"]
        out["gamma"] += scale * g["gamma"]
        out["vega_per_pt"] += scale * g["vega"] / 100
        out["theta_per_day"] += scale * g["theta"] / 365
    return out


def pnl_attribution(legs: list[Leg], S0: float, move: float, vol_shift: float, days: float,
                    r: float, T0: float, q: float = 0.0, multiplier: int = MULTIPLIER) -> dict:
    """Split the scenario P&L into greek pieces (a Taylor approximation) and compare with full repricing.

    delta = delta x dS; gamma = 1/2 gamma x dS^2; vega = vega x d(sigma); theta = theta x days.
    The residual is what the approximation misses (large moves, vanna/volga, changing theta).
    """
    g = position_greeks(legs, S0, r, T0, q, multiplier)
    dS = S0 * move
    parts = {
        "delta": g["delta"] * dS,
        "gamma": 0.5 * g["gamma"] * dS**2,
        "vega": g["vega_per_pt"] * vol_shift * 100,
        "theta": g["theta_per_day"] * days,
    }
    parts["approx_total"] = sum(parts.values())
    parts["full_reprice"] = scenario_pnl(legs, S0, move, vol_shift, days, r, T0, q, multiplier)
    parts["residual"] = parts["full_reprice"] - parts["approx_total"]
    return parts
