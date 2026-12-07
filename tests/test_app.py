"""Smoke test: the Streamlit page runs end to end on the hypothetical example without errors.

This checks that the app works (rubric criterion 3); it is not a check of the numbers,
which the other test files cover. Uses Streamlit's built-in headless AppTest, no browser.
"""
from pathlib import Path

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
