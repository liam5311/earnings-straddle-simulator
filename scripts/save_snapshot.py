"""Save a dated snapshot of option quotes, daily closes and past earnings dates for one ticker.

Run from the repository folder (needs internet; works in a Codespace or on your laptop):

    python scripts/save_snapshot.py ORCL

It writes three files to data/ named <source>_<TICKER>-<kind>_<YYYY-MM-DD>.csv. Open the
earnings file and check every BMO/AMC label against the company's press release: the label
is inferred from the announcement time Yahoo reports. Then record the files in the README's
Data section and commit them.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_sources import fetch_live, save_snapshot  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python scripts/save_snapshot.py TICKER")
    ticker = sys.argv[1].upper()
    live = fetch_live(ticker)
    for p in save_snapshot(ticker, live):
        print("saved", p)
    print("spot", live["spot"], "at", live["snapshot_utc"], "| next earnings:", live["next_earnings"])
