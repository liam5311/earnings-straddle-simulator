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
- 2026-12-07: Data: Yahoo Finance (live via yfinance, plus a dated AVGO snapshot in data/); hypothetical
  defaults clearly labelled. AVGO reports Wed 2026-12-09 after the close (confirmed on Broadcom IR).
- 2026-12-07: Critic run in a fresh session; 11 findings: 7 fixed with a new test, 3 fixed without a new test, 1 partly fixed and documented (dates, rounding, duplicates, sorting, labels),
  put-call parity check added after the snapshot showed a 15-minute quote delay.

## Next steps
1. Deploy on share.streamlit.io (branch main, app.py); put the link in README; test the Saved snapshot mode there.
2. Task C (teammate 1): DerivaGem implied-vol test.
3. Task E (teammate 2): team table, examiner practice with everyone, report into AI_LOG section 3.
4. Screenshots of the deployed app as a demo backup.

## Open questions
- American vs. European exercise for puts: is the European approximation acceptable for this scope?
