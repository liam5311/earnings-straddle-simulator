# PLAN.md

The team's working plan. Agents read and update this file, so a new session can pick up where
the last one stopped. Keep it short; replace old content instead of adding to it.

## Current goal
Demo on Tue 2026-12-08: deployed app on Streamlit Community Cloud, real AVGO snapshot in `data/`,
every member's own commit, critic and examiner logged in AI_LOG.md.

## Decisions so far
- 2026-12-07: Topic: options around earnings. Straddle and strangle simulator; question "why can an
  option lose money even when the stock moves in the predicted direction?"
- 2026-12-07: Units: $ per share for prices; $ per position (x100 x contracts) for P&L and greeks;
  rates and vols as annual decimals in code; calendar days / 365.
- 2026-12-07: Mid of bid/ask as the price; fall back to last trade only when flagged.
- 2026-12-07: One parallel IV shift for all options (simple, labelled as a limitation).
- 2026-12-07: IV-crush default from the term structure of two expirations (first idea, using the whole
  straddle as the event, double-counted normal volatility and gave a -87 point crush; replaced).
- 2026-12-07: Data: Yahoo Finance via yfinance (live, delayed) plus dated snapshots; hypothetical
  defaults clearly labelled. Demo ticker AVGO (reports Dec 9 after the close; confirm on IR page).

## Next steps
1. Task A in TEAM_TASKS.md: commit the AVGO snapshot and fill the Data table.
2. Deploy on share.streamlit.io (branch main, app.py); put the link in README.
3. Tasks B and C: textbook (Hull Ch. 19) and DerivaGem tests.
4. Task D: critic in a fresh session; log and fix.
5. Task E: team table, examiner practice.

## Open questions
- Yahoo Finance terms of use for a public snapshot: is a small dated educational snapshot OK, or do we
  keep snapshots out of the public repo and demo live? (Ask the instructor if unsure.)
- American vs. European exercise for puts: is the European approximation acceptable for this scope?
