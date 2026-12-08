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
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Task D: run the critic agent's instructions (.github/agents/critic.agent.md) in a separate, read-only session that had not seen the build; check and fix its findings | 11 findings: 7 fixed with a new test, 3 fixed without a new test, 1 partly fixed and documented (section 2) | Each fix has a test; 67 tests pass. The critic's own recomputation (separate Black-Scholes with erfc and Newton) matched the displayed ATM IV, greeks, P&L, break-even and crush to the cent |
| 2026-12-07 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Use only market data (our Yahoo snapshot) and textbook values as test references, no course numbers; add backup screenshots for the demo | Replaced the hand-calculation tests with hand calculations on the public AVGO quotes from our Yahoo snapshot (straddle 33.55, break-evens 276.45 / 343.55, implied move 10.80%); theta check switched to a small time step (with 4 days left, theta changes too fast for a one-day step) | 68 tests pass; screenshots of every tab saved in `docs/demo-backup-screenshots.pdf` |
| 2026-12-08 | Liam (liam5311) | Claude (Claude Opus 5.5, Anthropic) | Check the deployed app, re-run the critic in a separate read-only session, fix what holds up, and describe the Yahoo data use for a public repository | Kept the critic's findings after checking each (section 2, second pass); rejected nothing; wrote the terms note without claiming compliance, since publishing the snapshot is distribution whatever a note says | 76 tests pass; the deployed app checked by hand on the snapshot (tabs 1, 3, 4, 5 match the screenshots and the critic's independent numbers); live mode failure traced to Yahoo rate-limiting in the Streamlit log |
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

### Second critic pass (2026-12-08, commit `41534dd`)

A new read-only session ran `.github/agents/critic.agent.md` on the demo version. Its own Black-Scholes
recomputation (erfc with a secant solver, none of our code) matched every snapshot number on screen:
straddle 33.55, implied move 10.804%, IVs 124.87% / 134.28%, crush −82.8 points, tab ④ −\$462.94,
grid cells, and the tab ⑤ statistics. `pytest`: 70 passed on `41534dd`; 76 passed after the fixes (`4e850f7`).

| # | Finding | Severity | What we did | Test added | Commit |
|---|---|---|---|---|---|
| 1 | Hypothetical defaults valued the position at expiry on Tue 2026-12-08 (reaction day = expiry), so the IV crush had no effect; defaults could also put earnings on a weekend | high (demo) | Earnings default two business days ahead; default expiry = the Friday after the first reaction; warning whenever the scenario is valued at expiration | `test_hypothetical_defaults_value_the_position_before_expiry`, `test_warning_when_valued_at_expiration` | `867617b`, `4e850f7` |
| 2 | Grid caption said the chosen IV row was shown when it had been dropped (IV below the 1% floor) | med | Chosen row always kept; caption notes when the 1% floor applies | `test_grid_always_keeps_the_chosen_iv_row` | `867617b`, `4e850f7` |
| 3 | Download zip named by the UTC date | low | Download button removed | n/a | `483f5f3` |
| 4 | Saved snapshots dropped the next earnings date, so snapshot mode fell back to a placeholder | med | `save_snapshot` keeps the next earnings date; the app warns when a snapshot has none | `test_save_snapshot_keeps_the_next_earnings_date` | `867617b`, `4e850f7` |
| 5 | Live mode uses today's date even when quotes are older (weekend, before the open) | low | Not fixed; listed under Limitations | none | `867617b` |
| 6 | `test_directional_call_can_lose_on_a_correct_call` built its expected value from `bs_call` | med | Added independent expected values: numerical integration, and the critic's 5.006 / 3.547 | same test | `4e850f7` |
| 7 | Untested paths: later-expiry choice, parity box, strangle defaults, grid rows, live code | med | Tests added for the parity box, grid rows and a live fetch with no option chain; later-expiry choice and strangle defaults still untested | `test_parity_box_removes_the_iv_mismatch_warning`, `test_grid_always_keeps_the_chosen_iv_row`, `test_live_fetch_with_no_option_chain_raises_a_clear_error` | `4e850f7`, `351b8b7` |
| 8 | Counts of fixed critic findings disagreed across files | low | One count everywhere: 7 fixed with a new test, 3 without a new test, 1 partly fixed and documented | n/a | `867617b` |
| 9 | TEAM_TASKS showed Task E as open | low | Marked done | n/a | `867617b` |
| 10 | Follow-up rows cited "this commit"; no pytest count recorded | low | Commit hashes and counts recorded (this section and section 3) | n/a | this entry |
| 11 | Yahoo wording inconsistent ("public pages" vs no right to redistribute); collection method not stated | med | "Viewable by anyone but not licensed for redistribution" used throughout; `data/README.md` states that Claude copied the pages in a team member's browser and that section 2(d)(9) bars automated collection | n/a | `867617b`, `31811ae`, `2e6ad62` |
| 12 | Chapter numbers not checked against the book (Greek letters, trading strategies) | low | Chapters now named by title; only Ch. 15 (from the course template) is numbered | n/a | `867617b`, `4e850f7` |
| 13 | TEAM_TASKS called the jump "~10%" | low | Now "expected absolute size ~10%, standard deviation ~12.7%" | n/a | `867617b` |
| J | Tab ④ slider step 0.5 could not return to the 3.6% default | low | Step 0.1 | n/a | `867617b` |
| J | Earnings must be after the data date, so a report later today cannot be modelled | low | Listed under Limitations | n/a | `867617b` |

Also found while checking the deployed app on 2026-12-08: live mode on Streamlit Community Cloud received
prices and earnings dates but no usable option chain (the log shows Yahoo rate-limiting, HTTP 429), and the
app showed a misleading message. Live fetch now raises a clear error, the message lists the expirations
received, and the README notes that the saved snapshot is the reliable mode (`483f5f3`, `351b8b7`, `867617b`).

## 3. Examiner practice
Before the demo, run the examiner agent with `RUBRIC.md` and paste its report here. Practice scores
do not determine grades.

- **Date and commit reviewed:** 2026-12-07, `8ccf4e7` on `main` (Claude Opus 5.5, examiner.agent.md, read-only)
- **Team members, GitHub usernames, own-commit links:** Liam (liam5311) `c491be7`; Temitade (tadeyemi226) `47bb0be`; Sal Scavello (salscavello) `5bfa2d8`. All three checked on the GitHub commit pages: each author name links to that student's profile.
- **Evidence inspected:** RUBRIC.md, README.md, AGENTS.md, AI_LOG.md, TEAM_TASKS.md, data/README.md and the three AVGO CSVs, pricing.py, earnings.py, app.py (in part), all four test files, git history, docs/demo-backup-screenshots.pdf (pages 4–5), and the Actions job for `e74aff1`. GitHub shows that job succeeded. Commits after `e74aff1` change only README.md and AI_LOG.md.
- **Evidence it could not see:** the examiner did not open the live Streamlit app and did not run the team's tests. "69 passed" is the team's own report; the job page shows success but no count. The examiner recomputed some values with its own Black-Scholes code (not the team's): the DerivaGem IV, the tab ④ P&L and its break-even. Criterion 6 is based on typed answers in this practice, not the spoken demo.

**Practice questions**
1. *Implied move, units, cost (Liam).* Correct formula (33.55 / 310.53 = 10.80%), mid prices, first expiry after earnings; correctly said it covers the whole time to expiry, not only earnings day. **Needed a prompt:** first called \$33.55 the cost of one straddle; corrected to \$33.55 per share = \$3,355 per straddle (×100). First described the break-even at expiry; then correctly named the IV crush plus lost time value as the mechanism.
2. *DerivaGem check (Temitade).* Correct: \$309.31 is the parity-implied price, on the same clock as the delayed option quotes; DerivaGem is separate software, so it is independent; a pass does not validate the inputs or the model. abs=0.001 = 0.1 vol point ≈ \$1.29 per contract; actual gap ≈ 0.002 vol points (confirmed by the examiner's own calculation).
3. *Tab ④ attribution, changed input, failure case (Sal).* Correct signs (delta+gamma +\$657, vega −\$1,073, theta −\$610, full −\$463) and named vega as decisive. Half crush: −\$327, break-even 4.8% (confirmed). Correct explanation of the date-order error and its test. **Gap:** did not explain why the vega piece improves about \$530 but the full loss shrinks only \$136 (the greeks use today's vega; after 3 days, with the call in the money, real IV sensitivity is much smaller).
4. *Limitation (Liam).* Correct: buy at ask, sell at bid, so the loss is worse than −\$463; spreads widen around earnings. Merged two limitations (the term-structure crush estimate vs one IV change for every option); feedback separated them.
5. *Team decisions (Temitade).* Well-argued reason for the parity box being off by default; correctly predicted a bigger loss with the parity price (examiner's calculation, crush held at −83: about −\$571, break-even about 5.5%); holidays left as a documented limitation, with no holiday Dec 7–11.

| Criterion | Level | Maximum | Awarded | Evidence and next step |
|---|---|---|---|---|
| 1. Finance | 4 | 25 | 25.00 | Bounded question; method fits; hand values (\$3,355, 276.45/343.55, 10.80%) consistent; units and signs documented; observed, hypothetical and scenario inputs labelled; limitations not overstated. *Next:* `implied_move` docstring still says "earnings move" (should be "move to expiration"); README says the ATM straddle "equals" the expected absolute move, but it is approximately equal. |
| 2. Verification | 3 | 25 | 21.25 | Hull Ch. 15 and Greek Letters example, DerivaGem IV, Monte Carlo, finite differences, parity, AVGO hand calculations, invalid-input and date tests, tolerances and limits explained, CI green. *Gap:* the value after the crush (tab ④ −\$463) has identity and direction checks but no independently sourced number. *Next:* price the 310 call in DerivaGem at S = 321.71, σ = 41.87%, T = 1/365, r = 4% and test the app against it; record the pytest summary line for the reviewed commit; fix "67 tests" in TEAM_TASKS. |
| 3. Working app | 4 | 10 | 10.00 | AppTests (hypothetical warning, date-order error, AVGO snapshot, weekend valuation) passing in CI; clear run steps, requirements and sample data; 8-page backup PDF. Live app not opened by the examiner. *Next:* the grid's IV axis stops at −60 points while the default crush is −83; add that row or say so in the caption. |
| 4. Data and privacy | 3 | 10 | 8.50 | Source, times, checksums, split adjustment, mid/last rule and earnings timing (checked against Broadcom releases) documented; licensed data and secrets git-ignored. *Gap:* permitted use is asserted, not sourced. *Next:* cite Yahoo's terms and state what the public app's live-quote mode and Download button republish. |
| 5. Agent supervision | 3 | 10 | 8.50 | AI log rows give tool, model, changes and checks (e.g., double-counted crush caught); fresh read-only critic on `12ef676`; 11 findings, 9 fixed with named tests, 2 justified as limitations. *Gap:* follow-up from this practice not yet recorded; critic not re-run since `12ef676`. *Next:* log fixes from this report with commit hashes; re-run the critic on the demo version if time allows. |
| 6. Group presentation and demo (practice) | 3 | 15 | 12.75 | All three answered; checks and decisions explained well (Q2, Q3, Q5). Prompting needed on \$ per share vs \$ per position (Q1); two limitations merged (Q4); vega vs repricing gap not explained (Q3). *Next:* each speaker states the units of their number unprompted and practises the Q3 follow-up. |

**Team subtotal (criteria 1–6): 86.0 / 95**

| Student | GitHub username | Own-account commit link | Criterion 7 (5 or 0) |
|---|---|---|---|
| Liam | liam5311 | https://github.com/liam5311/earnings-straddle-simulator/commit/c491be7a3fd0567b141f7b82acc9bb68950d26ab | 5 |
| Temitade | tadeyemi226 | https://github.com/liam5311/earnings-straddle-simulator/commit/47bb0be7bb325b043edbb93e84b27ed234348cc9 | 5 |
| Sal Scavello | salscavello | https://github.com/liam5311/earnings-straddle-simulator/commit/5bfa2d8552d5811f2e1dce2f8a8434133676d4c9 | 5 |

Practice total per student: 86.0 + 5 = **91.0 / 100** (Liam, Temitade, Sal).

These are practice estimates against RUBRIC.md; the instructor determines grades. This review does not prove the app's numbers are correct, that privacy rules are met, or that every student understands the whole app.

### Follow-up on this practice report (2026-12-07)

We checked each point against the repository before acting. All of the "next" items below were
accurate; each is listed with the commit that addressed it.

| Examiner point | Checked? | What we did | Commit |
|---|---|---|---|
| 1. `implied_move` docstring says "earnings move" | Yes, confirmed | Now "move to expiration", with a pointer to the term-structure split | `df0408b` |
| 1. README says the ATM straddle "equals" the expected absolute move | Yes, confirmed | Now "approximately equals (exactly, when r = 0 and K = S)" | `df0408b` |
| 2. No independent number for the value after the crush (tab ④, −\$463) | Yes, confirmed | New test prices the call by numerical integration of the payoff (no Black-Scholes formula): entry IV reproduces \$16.50; value after the scenario \$11.8706; P&L −\$463 | `07e628b` |
| 2. DerivaGem price at S = 321.71, σ = 41.87%, T = 1/365 | Open | Optional for the team: add DerivaGem's number as a second outside check | n/a |
| 2. Record the pytest summary for the reviewed commit | Yes | `pytest`: 70 passed (local run, commit `c6539e3`); GitHub Actions runs the same suite on every push | `c6539e3` |
| 2. "67 tests" in TEAM_TASKS | Yes, confirmed | Updated to 70 | `df0408b` |
| 3. IV grid stops at −60 points; default crush is −83 | Yes, confirmed | Grid now includes the IV change chosen in the sidebar (default −83) and extends below it; caption names that row; backup screenshots refreshed | `df0408b`, `c6539e3` |
| 4. Permitted use asserted, not sourced | Yes, confirmed: Yahoo's Terms of Service give no right to redistribute (sections 2(h), 2(d)(9), 2(d)(10)) | README and `data/README.md` cite the terms. The repository was made private briefly, then public again because the Streamlit app could not deploy from it. README now states that the repository and app are a course testing environment, the snapshot is a small sample not intended for redistribution, and Yahoo's written permission was not obtained; `data/README.md` states how the snapshot was collected; the public Download button was removed | `c4b7f70`, `64e452c`, `483f5f3`, `1ba7001`, `867617b`, `31811ae` |
| 5. Follow-up from this practice not recorded | Yes | This table | `c4b7f70` |
| 5. Critic not re-run since `12ef676` | Done | Second critic pass on `41534dd`, 2026-12-08 (section 2) | `867617b`, `4e850f7` |
| 6. State units unprompted; Q3 follow-up (vega gap) | Team practice | Q3 answer: the vega bar uses today's vega (\$12.93 per point). After 3 days, with the call in the money and one day left, its vega is only about \$1.6–\$4.6 per point, so halving the crush moves the vega bar by \$530 (−\$1,073 to −\$543) but the real loss by only \$136 (−\$463 to −\$327) | n/a |
| README formatting | Found while checking | Sal's own-commit line given its bullet and its GitHub title (`5bfa2d8` "Update README.md") | `df0408b` |

Use the level conversion in `RUBRIC.md`. Mark evidence the examiner could not see "not assessed",
and report a complete total only when every criterion is assessed.

### Practice questions and answers

**Question 3 (changed input or failure case), answered by Sal Scavello (salscavello).** Tab ④ on the AVGO snapshot: buy the 310 call, AVGO rises about 3.6%, and the call still loses about $460.

**(a) Which P&L pieces are positive or negative, and which decides the result?** On tab 4 the 310 call costs $1,650. AVGO goes up 3.6%, and the stock move (delta + gamma) adds about +$657. The IV crush (vega) is the biggest negative at about −$1,073. Three days of time decay (theta) costs about −$610. Vega is the piece that decides the result. Fully repriced, the call loses $463, even though we got the direction right. The pieces are only an approximation, so the app also shows an "approximation error" bar of about +$563 to close the gap to the real, fully repriced −$463.

**(b) Changed input: half the IV drop.** If the crush were half as big (−42 vol points instead of −83), only the vega piece changes. It shrinks from −$1,073 to about −$543, so the P&L moves up. The loss drops from $463 to $327, but it's still a loss. The move needed to break even falls from 5.1% to about 4.8%.

**(c) Failure case: earnings date after expiration.** If the earnings date is after expiration, the app shows an error ("Dates must be in order") and no numbers at all. An option that expires before the report never sees the earnings move or the IV crush, so any P&L it showed would be meaningless and could mislead someone. `test_dates_out_of_order_show_an_error_not_a_number` in `tests/test_app.py` checks that the app shows the error and no results.
