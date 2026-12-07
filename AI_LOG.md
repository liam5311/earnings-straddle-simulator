# AI log

Three records in one file: how you used AI, what the critic found, and your examiner practice. Add
rows as you go; the rubric (criterion 5) looks for this file.

## 1. AI use
One row per meaningful use, as the syllabus requires. It also shows which parts you need to be able
to explain at the demo.

| Date | Who | Tool and model | What we asked | What we kept or changed | How we checked it |
|---|---|---|---|---|---|
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic), claude.ai with a code workspace | Build the earnings straddle/strangle app from the copied course template: `pricing.py` greeks and implied vol, `earnings.py`, `realized.py`, `data_sources.py`, `app.py`, tests, README, TEAM_TASKS | Kept the structure. Changed during the build: the first IV-crush estimate double-counted normal volatility (a -87 point crush for the default inputs), replaced by the two-expiration term-structure method; two dollar figures in test comments were wrong ($4.98/$3.71, actually $5.01/$3.55) and were corrected | 55 pytest tests against hand calculations, Hull's Ch. 15 example, Monte Carlo, finite differences and identities; headless run of every tab; screenshots of each tab checked by eye |
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Task A: collect a dated AVGO snapshot from Yahoo Finance pages (options for 3 expirations, 3 years of closes, earnings dates) | Kept. The files were checked against row counts and column sums taken on the Yahoo pages; earnings timing checked against Broadcom's press releases | Checksums matched exactly; the app runs on the snapshot (new AppTest). Found that the call and put IVs at 310 differ by 9 points because the option quotes are delayed 15 minutes against a real-time stock price; added a put-call parity check and option (`parity_spot`) |
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Task B: test the greeks against Hull's textbook Greek Letters example (S0 = 49, K = 50, r = 5%, sigma = 20%, T = 20 weeks) | Kept; values are Hull's textbook values (delta 0.522, gamma 0.066, vega 12.1, theta -4.31/yr, value $240,000 per 100,000 options), cross-checked in publicly available notes that reproduce the example, not from the AI's memory | Our functions give 0.5216, 0.0655, 12.105, -4.305 and $2.4005: all within the stated tolerances |
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Task D: run the critic agent's instructions (.github/agents/critic.agent.md) in a separate, read-only session that had not seen the build; check and fix its findings | Fixed 7 confirmed bugs and 2 judgment calls (section 2); left 2 as documented limitations | Each fix has a test; 67 tests pass. The critic's own recomputation (separate Black-Scholes with erfc and Newton) matched the displayed ATM IV, greeks, P&L, break-even and crush to the cent |
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Use only public data and textbook values as test references; add backup screenshots for the demo | Replaced the hand-calculation tests with hand calculations on the public AVGO quotes from our Yahoo snapshot (straddle 33.55, break-evens 276.45 / 343.55, implied move 10.80%); theta check switched to a small time step (with 4 days left, theta changes too fast for a one-day step) | 68 tests pass; screenshots of every tab saved in `docs/demo-backup-screenshots.pdf` |
| 2026-12-07 | Sal Scavello (salscavello) | Claude (Claude Opus 5.5, Anthropic) | Read TEAM_TASKS.md and explain Task E; draft the team contributions table | Kept the structure; edited the descriptions of each person's work | Checked usernames and commit links against the repo's commit history on GitHub |

## 2. Critic review
Run the critic agent in a **new chat session**, before each milestone and before the demo. Log every
finding, including the ones you decide not to fix, and say why. Check each finding yourself: a
second agent's opinion is not proof.

| Date | Commit reviewed | Finding | Severity (high/med/low) | What we did | Test added |
|---|---|---|---|---|---|
| 2026-12-07 | 12ef676 | 1. Snapshot date taken from the UTC stamp: an evening snapshot (e.g. 01:30 UTC = 8:30 pm ET) gets the next day, so time to expiry is one day short and every IV about 15% too high (app.py, data_sources.py) | high | Convert the stamp to New York time (`snapshot_date`); files named by New York date | `test_snapshot_date_uses_new_york_time`, `test_save_snapshot_names_files_by_new_york_date` |
| 2026-12-07 | 12ef676 | 2. After-close report on a Friday valued on Saturday: valuation default was earnings date + 1 calendar day, missing 2 days of theta (app.py) | high | `first_reaction_day` skips weekends (holidays not handled: listed as a limitation) | `test_first_reaction_day_skips_the_weekend`, `test_friday_after_close_is_valued_on_monday` |
| 2026-12-07 | 12ef676 | 3. Days to expiry rounded down by `int(T0 * 365)` (fails for 3, 6, 12, 24... days): a 3-day expiry could not be valued at expiry (app.py) | med | Compute integer `days_to_exp` once and use it everywhere | `test_three_day_expiry_can_be_valued_at_expiry` |
| 2026-12-07 | 12ef676 | 4. Headline called the straddle move 'the market's estimate of the earnings move', but it is the move to expiry (includes ordinary movement); tab 5 compared it with one-day moves, biased toward 'overpriced' (app.py, README) | med | Relabelled 'expected move to expiration'; tab 5 now compares one-day realized moves with the term-structure earnings-day estimate | covered by `test_term_structure_event_recovers_known_inputs` |
| 2026-12-07 | 12ef676 | 5. Duplicate earnings dates counted twice (data_sources.load_events) | med | Drop duplicate dates and sort | `test_duplicate_earnings_dates_count_once` |
| 2026-12-07 | 12ef676 | 6. Spread column labelled % but shown as a decimal (app.py) | low | Percent format | checked on screen |
| 2026-12-07 | 12ef676 | 7. Snapshot list sorted by file name, so ticker beats date (data_sources.list_snapshots) | low | Sort by the date in the file name | `test_snapshots_sorted_by_date_not_ticker` |
| 2026-12-07 | 12ef676 | 8. Live/snapshot spot and option quotes may be from different moments (judgment) | med | Confirmed on the AVGO snapshot: call and put IVs at 310 differ by 9 points (quotes delayed 15 min). Added a parity warning, a parity-implied stock price option, and per-page spot/time columns in the data | `test_parity_spot_recovers_the_stock_price` |
| 2026-12-07 | 12ef676 | 9. Test gaps: no test of the snapshot path, reaction day, or the /100 and /365 greek conversions; one test's expected value reused bs_call with unsourced comments | med | Added AppTests on the real snapshot, a finite-difference test of the position greeks' units, and the critic's independent recomputation in the comment | `test_snapshot_mode_runs_on_the_avgo_snapshot`, `test_position_greek_units_match_finite_differences` |
| 2026-12-07 | 12ef676 | 10. Hypothetical default prices broke put-call parity (call IV 93.5% vs put 89.5%); default expiry a Monday (judgment) | low | Default put 5.12 (parity-consistent); default expiry = first Friday after earnings | `test_app_runs_with_hypothetical_example` |
| 2026-12-07 | 12ef676 | 11. Hidden limits: 1% vol floor, grid filtered by ATM IV not each leg's, crush default could fall below the slider's -100 floor, IV solver capped at 500% (minor) | low | Grid filters by the lowest leg IV; slider floor extends to the default. Vol floor and 500% cap kept and listed under Limitations | none (documented) |

Checked by the critic with no problem found: Black-Scholes and greeks with q, implied-vol bounds, Hull's
4.76 / 0.81, the hand calculations, debit/credit and long/short signs, the 100 multiplier,
percent inputs, theta per day and vega per point, the term-structure algebra, BMO/AMC windows, the
mid/last fallback, the date-order guard, and the labelling of hypothetical inputs.

## 3. Examiner practice
Before the demo, run the examiner agent with `RUBRIC.md` and paste its report here. Practice scores
do not determine grades.

- Date and commit reviewed:
- Team members (3-5), GitHub usernames, and own-commit links:
- Evidence inspected and evidence it could not see:

| Criterion | Level | Maximum | Awarded | Evidence and next step |
|---|---|---|---|---|
| 1. Finance | | 25 | | |
| 2. Verification | | 25 | | |
| 3. Working app | | 10 | | |
| 4. Data and privacy | | 10 | | |
| 5. Agent supervision | | 10 | | |
| 6. Group presentation and demo (practice) | | 15 | | |

| Student | GitHub username | Own-account commit link | Criterion 7 (5 or 0) |
|---|---|---|---|
| | | | |

Use the level conversion in `RUBRIC.md`. Mark evidence the examiner could not see "not assessed",
and report a complete total only when every criterion is assessed.
