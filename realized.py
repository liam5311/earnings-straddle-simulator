"""Realized earnings moves from daily closing prices, and their comparison with implied moves.

Formulas only, no Streamlit code.

Timing convention (when the company reports):
- "BMO" (before market open): the reaction is close of the previous trading day -> close on the
  earnings date.
- "AMC" (after market close): the reaction is close on the earnings date -> close of the next
  trading day.
Moves are decimals (0.05 = +5%). Prices are closing prices in $ per share. Use prices that are
not adjusted for dividends if possible; split-adjusted prices are fine because both closes in a
window are adjusted by the same factor.
"""
from __future__ import annotations

import pandas as pd

TIMINGS = ("BMO", "AMC")


def first_reaction_day(event_date, timing: str):
    """First trading day whose close reflects the news: the earnings date for BMO, the next weekday for AMC.

    Weekends are skipped; exchange holidays are not (a limitation: e.g. AMC on the day before
    Thanksgiving gives Thursday, a holiday).
    """
    timing = str(timing).upper()
    if timing not in TIMINGS:
        raise ValueError(f"timing must be one of {TIMINGS}, got {timing!r}")
    d = pd.Timestamp(event_date).normalize()
    if timing == "AMC":
        d = d + pd.offsets.BDay(1)
    elif d.weekday() >= 5:  # a BMO date on a weekend reacts on Monday
        d = d + pd.offsets.BDay(1)
    return d.date()


def reaction_window(closes: pd.Series, event_date, timing: str) -> tuple:
    """(pre_date, pre_close, post_date, post_close) around one earnings date.

    closes: daily closes indexed by date (any order; weekends and holidays simply absent).
    Returns None if the window is not fully covered by the price history.
    """
    timing = str(timing).upper()
    if timing not in TIMINGS:
        raise ValueError(f"timing must be one of {TIMINGS}, got {timing!r}")
    s = closes.dropna().sort_index()
    s.index = pd.to_datetime(s.index).normalize()
    d = pd.Timestamp(event_date).normalize()
    if timing == "BMO":
        before, after = s[s.index < d], s[s.index >= d]
    else:  # AMC
        before, after = s[s.index <= d], s[s.index > d]
    if before.empty or after.empty:
        return None
    return before.index[-1], float(before.iloc[-1]), after.index[0], float(after.iloc[0])


def realized_moves(closes: pd.Series, events: pd.DataFrame) -> pd.DataFrame:
    """One row per earnings event with the pre/post closes and the realized move.

    events needs columns `date` and `timing` (BMO/AMC). If it also has `implied_move`
    (decimal, from the pre-earnings straddle), it is carried through.
    Events whose window is not covered by `closes` are dropped.
    """
    missing = {"date", "timing"} - set(events.columns)
    if missing:
        raise ValueError(f"events is missing column(s): {sorted(missing)}")
    rows = []
    for _, ev in events.iterrows():
        win = reaction_window(closes, ev["date"], ev["timing"])
        if win is None:
            continue
        pre_d, pre_c, post_d, post_c = win
        row = {"date": pd.Timestamp(ev["date"]).normalize(), "timing": str(ev["timing"]).upper(),
               "pre_date": pre_d, "pre_close": pre_c, "post_date": post_d, "post_close": post_c,
               "move": post_c / pre_c - 1}
        if "implied_move" in events.columns and pd.notna(ev.get("implied_move")):
            row["implied_move"] = float(ev["implied_move"])
        rows.append(row)
    out = pd.DataFrame(rows)
    if not out.empty:
        out["abs_move"] = out["move"].abs()
        if "implied_move" in out.columns:
            out["abs_minus_implied"] = out["abs_move"] - out["implied_move"]
        out = out.sort_values("date").reset_index(drop=True)
    return out


def compare_with_implied(abs_moves, implied: float) -> dict:
    """Summary of past absolute moves against today's implied move (all decimals).

    share_exceeding = fraction of past events whose absolute move was larger than `implied`,
    i.e. how often a long straddle bought at today's price would have been worth more than
    its cost at an expiration right after the event (ignoring time value left and costs).
    """
    s = pd.Series(abs_moves, dtype=float).dropna()
    if s.empty:
        raise ValueError("no realized moves to compare")
    if (s < 0).any():
        raise ValueError("absolute moves cannot be negative")
    return {
        "n": int(s.size),
        "mean_abs": float(s.mean()),
        "median_abs": float(s.median()),
        "max_abs": float(s.max()),
        "share_exceeding": float((s > implied).mean()),
        "implied": float(implied),
    }
