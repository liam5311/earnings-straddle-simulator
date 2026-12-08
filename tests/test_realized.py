"""Tests for realized earnings moves (realized.py) and data helpers (data_sources.py).

The price series here are small SYNTHETIC fixtures written for the tests, so every expected
value can be worked out by hand. They are not market data.
"""
import pandas as pd
import pytest

from data_sources import (
    first_expiry_after, list_snapshots, load_events, load_option_snapshot, load_prices, nearest_strike,
    quote_mid, save_snapshot, snapshot_date, timing_from_timestamp,
)
from realized import compare_with_implied, first_reaction_day, reaction_window, realized_moves

# Thu 2026-01-08 .. Tue 2026-01-13; the weekend (10th, 11th) is absent, as in real data
CLOSES = pd.Series(
    [100.0, 104.0, 98.8, 110.0],
    index=pd.to_datetime(["2026-01-08", "2026-01-09", "2026-01-12", "2026-01-13"]),
)


def test_bmo_window_uses_previous_close_and_same_day_close():
    # Before the open on Mon 12th: previous close is Fri 9th (104), reaction close Mon 12th (98.8)
    pre_d, pre_c, post_d, post_c = reaction_window(CLOSES, "2026-01-12", "BMO")
    assert (pre_d, pre_c, post_d, post_c) == (pd.Timestamp("2026-01-09"), 104.0, pd.Timestamp("2026-01-12"), 98.8)


def test_amc_window_skips_the_weekend():
    # After the close on Fri 9th: from Fri close 104 to Mon close 98.8 -> 98.8/104 - 1 = -5%
    win = reaction_window(CLOSES, "2026-01-09", "amc")
    assert win[0] == pd.Timestamp("2026-01-09") and win[2] == pd.Timestamp("2026-01-12")
    assert win[3] / win[1] - 1 == pytest.approx(-0.05)


def test_window_outside_history_is_none_and_bad_timing_rejected():
    assert reaction_window(CLOSES, "2026-01-13", "AMC") is None  # no next-day close yet
    assert reaction_window(CLOSES, "2026-01-08", "BMO") is None  # no previous close
    with pytest.raises(ValueError):
        reaction_window(CLOSES, "2026-01-09", "during")


def test_realized_moves_table_hand_calc():
    events = pd.DataFrame({"date": ["2026-01-08", "2026-01-12", "2026-01-13"],
                           "timing": ["AMC", "AMC", "AMC"], "implied_move": [0.03, 0.06, 0.05]})
    out = realized_moves(CLOSES, events)
    # 8th AMC: 100 -> 104 = +4%; 12th AMC: 98.8 -> 110 = +11.336%; 13th has no next close -> dropped
    assert list(out["date"]) == [pd.Timestamp("2026-01-08"), pd.Timestamp("2026-01-12")]
    assert out["move"].tolist() == pytest.approx([0.04, 110 / 98.8 - 1])
    assert out["abs_minus_implied"].tolist() == pytest.approx([0.01, 110 / 98.8 - 1 - 0.06])


def test_realized_moves_requires_columns():
    with pytest.raises(ValueError):
        realized_moves(CLOSES, pd.DataFrame({"date": ["2026-01-09"]}))


def test_compare_with_implied_hand_calc():
    # moves 2%, 4%, 6%, 8% against an implied 5%: mean 5%, median 5%, 2 of 4 exceed
    stats = compare_with_implied([0.02, 0.04, 0.06, 0.08], 0.05)
    assert stats["mean_abs"] == pytest.approx(0.05)
    assert stats["median_abs"] == pytest.approx(0.05)
    assert stats["share_exceeding"] == pytest.approx(0.5)
    assert stats["n"] == 4
    with pytest.raises(ValueError):
        compare_with_implied([], 0.05)
    with pytest.raises(ValueError):
        compare_with_implied([-0.01], 0.05)


def test_quote_mid_and_fallbacks():
    assert quote_mid(1.00, 1.20) == (pytest.approx(1.10), "mid")
    assert quote_mid(0.0, 0.0, 0.85)[1].startswith("last trade")  # no market -> last trade, flagged
    assert quote_mid(1.30, 1.20, 1.25)[1].startswith("last trade")  # crossed quote -> not trusted
    with pytest.raises(ValueError):
        quote_mid(0, 0, 0)


def test_nearest_strike_and_expiry():
    assert nearest_strike([95, 100, 105, 110], 103.2) == 105
    assert nearest_strike([95, 100, 105], 102.5) == 100  # tie -> lower strike
    assert first_expiry_after(["2026-12-11", "2026-12-04", "2026-12-18"], "2026-12-10") == "2026-12-11"
    with pytest.raises(ValueError):
        first_expiry_after(["2026-12-04"], "2026-12-10")


def test_timing_inferred_from_announcement_time():
    assert timing_from_timestamp(pd.Timestamp("2026-12-10 16:05", tz="America/New_York")) == "AMC"
    assert timing_from_timestamp(pd.Timestamp("2026-12-10 07:00", tz="America/New_York")) == "BMO"
    assert timing_from_timestamp(pd.Timestamp("2026-12-10 12:00", tz="UTC")) == "BMO"  # 7:00 New York


def test_snapshot_round_trip(tmp_path):
    # The data itself: what we save is what we load back
    live = {
        "snapshot_utc": "2026-12-07 15:00 UTC",
        "options": pd.DataFrame([{"ticker": "TEST", "snapshot_utc": "2026-12-07 15:00 UTC", "spot": 100.0,
                                  "expiry": "2026-12-11", "kind": "call", "strike": 100.0, "bid": 2.0,
                                  "ask": 2.2, "last": 2.1, "volume": 10, "open_interest": 50}]),
        "closes": CLOSES,
        "events": pd.DataFrame({"date": ["2026-01-09"], "timing": ["AMC"]}),
    }
    p_opt, p_px, p_ev = save_snapshot("test", live, tmp_path)
    assert p_opt.name == "yahoo_TEST-options_2026-12-07.csv"
    assert load_option_snapshot(p_opt)["bid"].iloc[0] == 2.0
    assert load_prices(p_px).equals(CLOSES.rename("close").rename_axis("date"))
    assert load_events(p_ev)["timing"].iloc[0] == "AMC"


def test_load_events_rejects_bad_timing(tmp_path):
    p = tmp_path / "ev.csv"
    p.write_text("date,timing\n2026-01-09,noon\n")
    with pytest.raises(ValueError):
        load_events(p)


# ---- fixes for the critic's findings (AI_LOG.md, section 2)

def test_first_reaction_day_skips_the_weekend():
    # Calendar check: Fri 2026-12-11 after the close -> first reaction close is Mon 2026-12-14
    assert str(first_reaction_day("2026-12-11", "AMC")) == "2026-12-14"
    assert str(first_reaction_day("2026-12-09", "AMC")) == "2026-12-10"  # Wed -> Thu
    assert str(first_reaction_day("2026-12-09", "BMO")) == "2026-12-09"
    with pytest.raises(ValueError):
        first_reaction_day("2026-12-09", "noon")


def test_snapshot_date_uses_new_york_time():
    # 01:30 UTC on Dec 8 is 8:30 pm on Mon Dec 7 in New York (EST = UTC-5)
    assert str(snapshot_date("2026-12-08 01:30 UTC")) == "2026-12-07"
    assert str(snapshot_date("2026-12-07 17:19 UTC")) == "2026-12-07"


def test_save_snapshot_names_files_by_new_york_date(tmp_path):
    live = {"snapshot_utc": "2026-12-08 01:30 UTC",
            "options": pd.DataFrame(columns=["ticker"]), "closes": CLOSES,
            "events": pd.DataFrame({"date": ["2026-01-09"], "timing": ["AMC"]})}
    assert save_snapshot("x", live, tmp_path)[0].name == "yahoo_X-options_2026-12-07.csv"


def test_duplicate_earnings_dates_count_once(tmp_path):
    p = tmp_path / "ev.csv"
    p.write_text("date,timing\n2026-09-03,AMC\n2026-09-03,AMC\n2026-06-04,AMC\n")
    ev = load_events(p)
    assert len(ev) == 2 and list(ev["date"].dt.strftime("%m-%d")) == ["06-04", "09-03"]


def test_snapshots_sorted_by_date_not_ticker(tmp_path):
    for name in ["yahoo_ORCL-options_2026-11-01.csv", "yahoo_AVGO-options_2026-12-20.csv"]:
        (tmp_path / name).write_text("x")
    assert list_snapshots("options", tmp_path)[0].name == "yahoo_AVGO-options_2026-12-20.csv"


def test_live_fetch_with_no_option_chain_raises_a_clear_error(monkeypatch):
    # Failure case seen on the deployed app (2026-12-08): Yahoo returned prices and earnings dates
    # but no option expirations to the cloud server. A FAKE yfinance module stands in for Yahoo
    # (no network); the fetch must stop with a clear message, not hand the app an empty chain.
    import sys
    import types

    from data_sources import fetch_live

    class FakeTicker:
        options = ()

        def __init__(self, symbol):
            pass

        def history(self, period, auto_adjust):
            return pd.DataFrame({"Close": [310.0, 311.0]}, index=pd.to_datetime(["2026-12-04", "2026-12-07"]))

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=FakeTicker))
    with pytest.raises(ValueError, match="no option expirations"):
        fetch_live("AVGO")


def test_save_snapshot_keeps_the_next_earnings_date(tmp_path):
    # Found in the second critic pass: saved snapshots dropped the upcoming report, so the app fell back
    # to a placeholder date. The next earnings date is now written with the past events.
    live = {"snapshot_utc": "2026-12-07 17:19 UTC", "options": pd.DataFrame(columns=["ticker"]), "closes": CLOSES,
            "events": pd.DataFrame({"date": [pd.Timestamp("2026-09-02")], "timing": ["AMC"]}),
            "next_earnings": (pd.Timestamp("2026-12-09"), "AMC")}
    ev = load_events(save_snapshot("x", live, tmp_path)[2])
    assert list(ev["date"].dt.strftime("%Y-%m-%d")) == ["2026-09-02", "2026-12-09"]
