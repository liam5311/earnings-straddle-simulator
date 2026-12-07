"""Smoke test: the Streamlit page runs end to end on the hypothetical example without errors.

This checks that the app works (rubric criterion 3); it is not a check of the numbers,
which the other test files cover. Uses Streamlit's built-in headless AppTest, no browser.
"""
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def run_app():
    return AppTest.from_file(APP, default_timeout=60).run()


def test_app_runs_with_hypothetical_example():
    at = run_app()
    assert not at.exception
    assert not at.error
    labels = [m.label for m in at.metric]
    assert any(label.startswith("Implied move") for label in labels)


def test_app_shows_hypothetical_warning():
    at = run_app()
    assert any("Hypothetical example" in w.value for w in at.warning)


def test_strangle_and_short_side_run():
    at = run_app()
    at.sidebar.selectbox[0].set_value("Strangle").run()
    at.sidebar.radio[2].set_value("Short (sell)").run()
    assert not at.exception and not at.error


def test_dates_out_of_order_show_an_error_not_a_number():
    at = run_app()
    at.sidebar.date_input[1].set_value(at.sidebar.date_input[0].value).run()  # expiration = earnings date
    assert at.error and "Dates must be in order" in at.error[0].value
    assert not at.metric  # no results shown for invalid inputs


# ---- added after the critic review (AI_LOG.md, section 2): the snapshot path and date handling

def test_snapshot_mode_runs_on_the_avgo_snapshot():
    # Uses the dated Yahoo snapshot in data/ (AVGO, 2026-12-07). Dates come from the files:
    # next earnings Wed 2026-12-09 AMC -> first expiry after it is 2026-12-11; reaction close Thu
    # 2026-12-10 is 3 calendar days after the data date.
    at = run_app()
    at.sidebar.radio[0].set_value("Saved snapshot (data/ folder)").run()
    assert not at.exception and not at.error
    assert str(at.sidebar.date_input[0].value) == "2026-12-09"
    assert at.sidebar.selectbox[1].value == "2026-12-11"
    assert at.sidebar.slider[0].value == 3
    assert any("Data date: 2026-12-07" in c.value for c in at.caption)


def test_friday_after_close_is_valued_on_monday():
    # Calendar check: earnings Fri 2026-12-11 AMC, data date 2026-12-07 -> first reaction close
    # Mon 2026-12-14, 7 calendar days later (not Saturday, 5 days)
    at = run_app()
    at.sidebar.radio[0].set_value("Saved snapshot (data/ folder)").run()
    at.sidebar.date_input[0].set_value(pd.Timestamp("2026-12-11").date()).run()
    assert not at.exception and not at.error
    assert at.sidebar.selectbox[1].value == "2026-12-18"
    assert at.sidebar.slider[0].value == 7


def test_three_day_expiry_can_be_valued_at_expiry():
    # Arithmetic: int(3 / 365 * 365) == 2 in floating point, which used to cap the slider at 2 days
    at = run_app()
    today = at.sidebar.date_input[0].value - pd.Timedelta(days=2)
    at.sidebar.date_input[0].set_value(today + pd.Timedelta(days=1)).run()
    at.sidebar.date_input[1].set_value(today + pd.Timedelta(days=3)).run()
    assert not at.exception and not at.error
    assert at.sidebar.slider[0].max == 3
