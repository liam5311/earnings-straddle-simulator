"""Loading and saving market data: dated snapshots in data/, and live delayed quotes from Yahoo Finance.

No Streamlit code here. yfinance is imported inside the functions that need it, so the tests
(which never touch the network) do not depend on it.

Snapshot files (see README, Data section), all saved by `save_snapshot`:
- data/yahoo_<TICKER>-options_<YYYY-MM-DD>.csv   one row per option quote
- data/yahoo_<TICKER>-prices_<YYYY-MM-DD>.csv    daily closes (date, close)
- data/yahoo_<TICKER>-earnings_<YYYY-MM-DD>.csv  past earnings dates (date, timing[, implied_move])
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
OPTION_COLUMNS = ["ticker", "snapshot_utc", "spot", "expiry", "kind", "strike", "bid", "ask", "last",
                  "volume", "open_interest"]


# ------------------------------------------------------------------ quote helpers -----------

def quote_mid(bid: float, ask: float, last: float | None = None) -> tuple[float, str]:
    """Price to use for one option and where it came from.

    Mid of bid and ask when both are positive and ask >= bid; otherwise the last trade,
    flagged, because a last trade can be hours old.
    """
    if pd.notna(bid) and pd.notna(ask) and bid > 0 and ask > 0 and ask >= bid:
        return (bid + ask) / 2, "mid"
    if last is not None and pd.notna(last) and last > 0:
        return float(last), "last trade (no valid bid/ask)"
    raise ValueError("no usable price: bid/ask missing or crossed and no last trade")


def nearest_strike(strikes, S: float) -> float:
    """Listed strike closest to the stock price S (the at-the-money strike)."""
    strikes = sorted(set(float(k) for k in strikes))
    if not strikes:
        raise ValueError("no strikes")
    return min(strikes, key=lambda k: (abs(k - S), k))


def first_expiry_after(expiries, event_date) -> str:
    """First listed expiration on or after the earnings reaction day.

    For an after-close report, the expiry must be after the earnings date; for a pre-open report,
    on or after it. We require strictly after the earnings date to be safe for both.
    """
    d = pd.Timestamp(event_date).normalize()
    later = sorted(e for e in expiries if pd.Timestamp(e).normalize() > d)
    if not later:
        raise ValueError("no listed expiration after the earnings date")
    return later[0]


def timing_from_timestamp(ts) -> str:
    """BMO if the announcement time is before noon (exchange time), else AMC. An inference: check it."""
    t = pd.Timestamp(ts)
    if t.tzinfo is not None:
        t = t.tz_convert("America/New_York")
    return "BMO" if t.hour < 12 else "AMC"


# ------------------------------------------------------------------ snapshot files ----------

def snapshot_date(stamp: str):
    """Trading date (New York) of a snapshot stamped like '2026-12-08 01:30 UTC'.

    8:30 pm in New York is already the next day in UTC, so the date must be converted before use.
    """
    t = pd.Timestamp(str(stamp).replace(" UTC", ""), tz="UTC")
    return t.tz_convert("America/New_York").date()


def list_snapshots(kind: str = "options", folder: Path | None = None) -> list[Path]:
    """Snapshot files of one kind (options, prices, earnings), newest date first, then by name."""
    files = (folder or DATA_DIR).glob(f"*-{kind}_*.csv")
    return sorted(files, key=lambda p: (p.stem.rsplit("_", 1)[-1], p.name), reverse=True)


def load_option_snapshot(path) -> pd.DataFrame:
    """Read an options snapshot and check its columns."""
    df = pd.read_csv(path)
    missing = set(OPTION_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"{Path(path).name} is missing column(s): {sorted(missing)}")
    if df.empty:
        raise ValueError(f"{Path(path).name} has no rows")
    return df


def load_prices(path) -> pd.Series:
    """Daily closes from a prices snapshot as a Series indexed by date."""
    df = pd.read_csv(path, parse_dates=["date"])
    if df["date"].duplicated().any():
        raise ValueError("duplicate dates in price file")
    return df.set_index("date")["close"].sort_index()


def load_events(path) -> pd.DataFrame:
    """Earnings events (date, timing[, implied_move]) from a CSV."""
    df = pd.read_csv(path, parse_dates=["date"])
    bad = ~df["timing"].astype(str).str.upper().isin(["BMO", "AMC"])
    if bad.any():
        raise ValueError("timing must be BMO or AMC on every row")
    # Yahoo's list can repeat a date; one event must count once
    return df.drop_duplicates(subset="date", keep="first").sort_values("date").reset_index(drop=True)


# ------------------------------------------------------------------ live data (Yahoo) -------

def fetch_live(ticker: str, price_years: int = 5) -> dict:
    """Delayed quotes and history from Yahoo Finance via yfinance. Needs internet.

    Returns dict(spot, snapshot_utc, expiries, options (DataFrame, all expiries is too slow, so
    only the first 8), closes (Series), events (DataFrame of past events), next_earnings).
    """
    import yfinance as yf  # imported here so tests do not need it

    t = yf.Ticker(ticker)
    snap = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    hist = t.history(period=f"{price_years}y", auto_adjust=False)
    if hist.empty:
        raise ValueError(f"no price history for {ticker!r}")
    closes = hist["Close"].copy()
    closes.index = pd.to_datetime(closes.index).tz_localize(None).normalize()
    spot = float(closes.iloc[-1])
    expiries = list(t.options)
    if not expiries:
        # Yahoo often returns no option chain to cloud servers (e.g. Streamlit Community Cloud)
        raise ValueError(f"Yahoo returned no option expirations for {ticker!r}; it often blocks cloud "
                         "servers. Use the saved snapshot, or try again later")
    rows = []
    for exp in expiries[:8]:
        chain = t.option_chain(exp)
        for kind, df in (("call", chain.calls), ("put", chain.puts)):
            for _, o in df.iterrows():
                rows.append({"ticker": ticker.upper(), "snapshot_utc": snap, "spot": spot, "expiry": exp,
                             "kind": kind, "strike": o["strike"], "bid": o["bid"], "ask": o["ask"],
                             "last": o["lastPrice"], "volume": o.get("volume"),
                             "open_interest": o.get("openInterest")})
    options = pd.DataFrame(rows, columns=OPTION_COLUMNS)
    if options.empty:
        raise ValueError(f"Yahoo returned no option quotes for {ticker!r}. Use the saved snapshot, or try again later")
    events, next_earn = pd.DataFrame(columns=["date", "timing"]), None
    try:
        ed = t.get_earnings_dates(limit=24)
        if ed is not None and not ed.empty:
            stamps = pd.Series(ed.index)
            now = pd.Timestamp.now(tz="America/New_York")
            past = [s for s in stamps if s < now]
            future = sorted(s for s in stamps if s >= now)
            events = pd.DataFrame({"date": [pd.Timestamp(s).tz_localize(None).normalize() if s.tzinfo is None
                                            else s.tz_convert("America/New_York").tz_localize(None).normalize()
                                            for s in past],
                                   "timing": [timing_from_timestamp(s) for s in past]})
            if future:
                f = future[0]
                next_earn = (f.tz_convert("America/New_York").tz_localize(None).normalize(), timing_from_timestamp(f))
    except Exception:  # Yahoo sometimes blocks this endpoint; the app falls back to manual dates
        pass
    return {"spot": spot, "snapshot_utc": snap, "expiries": expiries, "options": options,
            "closes": closes, "events": events, "next_earnings": next_earn}


def save_snapshot(ticker: str, live: dict, folder: Path = DATA_DIR) -> list[Path]:
    """Write the three dated snapshot files for `ticker` and return their paths."""
    folder.mkdir(parents=True, exist_ok=True)
    day = snapshot_date(live["snapshot_utc"]).isoformat()  # New York trading date, not the UTC date
    t = ticker.upper()
    paths = [folder / f"yahoo_{t}-options_{day}.csv", folder / f"yahoo_{t}-prices_{day}.csv",
             folder / f"yahoo_{t}-earnings_{day}.csv"]
    live["options"].to_csv(paths[0], index=False)
    live["closes"].rename("close").rename_axis("date").reset_index().to_csv(paths[1], index=False)
    events = live["events"]
    if live.get("next_earnings"):  # keep the upcoming report too: the app uses it as the default earnings date
        d, timing = live["next_earnings"]
        events = pd.concat([events, pd.DataFrame({"date": [pd.Timestamp(d)], "timing": [timing]})], ignore_index=True)
    events.to_csv(paths[2], index=False)
    return paths
