"""Black-Scholes-Merton prices, greeks and implied volatility.

Keep this file free of Streamlit code so every function can be tested with pytest.

Units (used everywhere in this project):
- S, K: dollars per share.
- r, q, sigma: annual decimals (0.05 means 5% per year). q is a continuous dividend yield.
- T: years to expiration (calendar days / 365).
Options are European. US single-stock options are American; for a short-dated option on a
stock that pays no dividend before expiry, the early-exercise premium of a call is zero and
that of a put is small, so the European formula is the standard approximation.
"""
from math import erf, exp, log, pi, sqrt

CALL = "call"
PUT = "put"


def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function N(x)."""
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def norm_pdf(x: float) -> float:
    """Standard normal density N'(x)."""
    return exp(-0.5 * x * x) / sqrt(2.0 * pi)


def _check_kind(kind: str) -> None:
    if kind not in (CALL, PUT):
        raise ValueError(f"kind must be '{CALL}' or '{PUT}', got {kind!r}")


def bs_d1_d2(S: float, K: float, r: float, sigma: float, T: float, q: float = 0.0) -> tuple[float, float]:
    """Black-Scholes-Merton d1 and d2 with continuous dividend yield q."""
    if S <= 0 or K <= 0 or sigma <= 0 or T <= 0:
        raise ValueError("S, K, sigma and T must be positive")
    d1 = (log(S / K) + (r - q + 0.5 * sigma**2) * T) / (sigma * sqrt(T))
    return d1, d1 - sigma * sqrt(T)


def bs_call(S: float, K: float, r: float, sigma: float, T: float, q: float = 0.0) -> float:
    """European call price per share ($)."""
    d1, d2 = bs_d1_d2(S, K, r, sigma, T, q)
    return S * exp(-q * T) * norm_cdf(d1) - K * exp(-r * T) * norm_cdf(d2)


def bs_put(S: float, K: float, r: float, sigma: float, T: float, q: float = 0.0) -> float:
    """European put price per share ($)."""
    d1, d2 = bs_d1_d2(S, K, r, sigma, T, q)
    return K * exp(-r * T) * norm_cdf(-d2) - S * exp(-q * T) * norm_cdf(-d1)


def bs_price(kind: str, S: float, K: float, r: float, sigma: float, T: float, q: float = 0.0) -> float:
    """Price per share of a European call or put. At or after expiry (T <= 0) returns the payoff."""
    _check_kind(kind)
    if T <= 0:
        return max(S - K, 0.0) if kind == CALL else max(K - S, 0.0)
    return bs_call(S, K, r, sigma, T, q) if kind == CALL else bs_put(S, K, r, sigma, T, q)


def bs_greeks(kind: str, S: float, K: float, r: float, sigma: float, T: float, q: float = 0.0) -> dict:
    """Greeks of one option, per share.

    Returns a dict with:
    - delta: $ change in option price per $1 change in S.
    - gamma: change in delta per $1 change in S.
    - vega: $ change in option price per 1.00 (100 percentage points) change in sigma.
      Divide by 100 for "per 1 vol point", which is how the app displays it.
    - theta: $ change in option price per year of time passing (negative for a long option).
      Divide by 365 for "per calendar day", which is how the app displays it.
    """
    _check_kind(kind)
    d1, d2 = bs_d1_d2(S, K, r, sigma, T, q)
    disc_q, disc_r, sq = exp(-q * T), exp(-r * T), sqrt(T)
    gamma = disc_q * norm_pdf(d1) / (S * sigma * sq)
    vega = S * disc_q * norm_pdf(d1) * sq
    common_theta = -S * disc_q * norm_pdf(d1) * sigma / (2 * sq)
    if kind == CALL:
        delta = disc_q * norm_cdf(d1)
        theta = common_theta - r * K * disc_r * norm_cdf(d2) + q * S * disc_q * norm_cdf(d1)
    else:
        delta = -disc_q * norm_cdf(-d1)
        theta = common_theta + r * K * disc_r * norm_cdf(-d2) - q * S * disc_q * norm_cdf(-d1)
    return {"delta": delta, "gamma": gamma, "vega": vega, "theta": theta}


def implied_vol(
    price: float, kind: str, S: float, K: float, r: float, T: float, q: float = 0.0,
    lo: float = 1e-4, hi: float = 5.0, tol: float = 1e-8, max_iter: int = 200,
) -> float:
    """Implied volatility (annual decimal) that makes the BSM price equal `price` (per share).

    Uses bisection, which always converges because the BSM price rises with sigma.
    Raises ValueError if the price is outside the no-arbitrage bounds
    (below intrinsic value or above the upper bound), or not reachable with sigma in [lo, hi].
    """
    _check_kind(kind)
    if T <= 0:
        raise ValueError("T must be positive to back out an implied volatility")
    fwd_s, fwd_k = S * exp(-q * T), K * exp(-r * T)
    lower = max(fwd_s - fwd_k, 0.0) if kind == CALL else max(fwd_k - fwd_s, 0.0)
    upper = fwd_s if kind == CALL else fwd_k
    if not (lower < price < upper):
        raise ValueError(
            f"{kind} price {price:.4f} is outside the no-arbitrage range ({lower:.4f}, {upper:.4f})"
        )
    f_lo = bs_price(kind, S, K, r, lo, T, q) - price
    f_hi = bs_price(kind, S, K, r, hi, T, q) - price
    if f_lo > 0 or f_hi < 0:
        raise ValueError("no implied volatility between {lo} and {hi}".format(lo=lo, hi=hi))
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        f_mid = bs_price(kind, S, K, r, mid, T, q) - price
        if abs(f_mid) < tol or (hi - lo) < tol:
            return mid
        if f_mid > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)
