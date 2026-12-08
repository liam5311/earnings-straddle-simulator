# Data notes: AVGO snapshot, Monday 2026-12-07

Source: **Yahoo Finance** (finance.yahoo.com) web pages, viewable by anyone but not licensed for redistribution, read on 2026-12-07 between
12:19 and 12:25 PM ET (17:19–17:25 UTC). Yahoo's Terms of Service give no right to redistribute
this data (sections 2(h), 2(d)(9), 2(d)(10); see the Data section of the main README). This is a
small course test sample, not intended for redistribution; we have not obtained Yahoo's written
permission. The snapshot
is deliberately small (three expirations, strikes $265–$355, one ticker).

| File | Rows | What it holds | Read from |
|---|---|---|---|
| `yahoo_AVGO-options_2026-12-07.csv` | 150 | Bid, ask, last, volume, open interest for calls and puts expiring 2026-12-11 (74), 2026-12-18 (58) and 2027-01-15 (18), strikes 265–355 | Options page, one page per expiry, 12:19:28, 12:20:26 and 12:21:34 PM ET |
| `yahoo_AVGO-prices_2026-12-07.csv` | 755 | Daily closes 2023-12-01 to 2026-12-04, split-adjusted (10-for-1 split, July 2024), not dividend-adjusted | Historical Data page |
| `yahoo_AVGO-earnings_2026-12-07.csv` | 13 | Earnings dates Dec 2023 to Sep 2026, plus the next one (2026-12-09), all after the close (AMC) | Earnings calendar page |

**How it was collected:** Claude (an AI assistant; see `AI_LOG.md`) opened the pages in a team member's
browser and copied the table rows; the checksums below confirm the copy. Section 2(d)(9) of Yahoo's terms
bars collecting data from its services by automated means; we record how this snapshot was made rather
than claim otherwise.

**Checks we did**
- Each options page and the price history were copied with a checksum (row count and the sums of
  bid, ask, last, volume, open interest, or closes). Our files reproduce every checksum exactly.
- No duplicate dates in the price file; dates in order. Today's (2026-12-07) intraday row was left out
  because it is not a close.
- Earnings timing: Yahoo lists 4 PM ET for every event. Broadcom's own releases confirm "after the close"
  for 2025-12-11, 2026-09-02 (released 4:15 PM ET) and the next report on **Wednesday 2026-12-09**
  (announced 2026-11-09; call at 5:00 PM ET). Yahoo shows no reported EPS for 2026-09-02, but
  Broadcom's release confirms results came out that day.

**Things to know when using it**
- `spot` = 310.53, the real-time Nasdaq price at 12:19:28 PM ET. Yahoo's **option quotes are delayed
  15 minutes**, so they belong to a slightly earlier stock price. Put-call parity on the 310 call and
  put implies about 309.31 (see `earnings.parity_spot` and the sidebar box in the app). The columns
  `page_spot` and `page_time_et` record the stock price and time shown on each options page.
- Strikes with zero or crossed bid/ask fall back to the last trade in the app, and are flagged there.
- AVGO pays a quarterly dividend ($0.65 per share in 2026); Yahoo's history shows ex-dates around the
  20th–22nd of March, June, September and December. If the next one falls before 2027-01-15, it
  slightly affects that expiration's prices: set the dividend yield in the sidebar to test it.
- The Dec 2026 earnings row has no realized move yet (the report is after the snapshot); the app drops it
  from the realized-move table and uses it as the default earnings date.
