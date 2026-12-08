# Earnings Straddle Simulator

MSF 8615 Derivatives, Villanova University · Team: Liam (liam5311), Temitade (tadeyemi226), Sal Scavello (salscavello)

**Live app:** [earnings-straddle-simulator.streamlit.app](https://earnings-straddle-simulator-9kx6jtsfykzygwbx8tczju.streamlit.app/) · **Demo backup:** [screenshots of every tab (PDF)](docs/demo-backup-screenshots.pdf)

## The question
**Why can an option lose money even when the stock moves in the predicted direction?**
Before an earnings announcement, option prices include the expected jump, so implied volatility (IV)
is high. After the news, IV collapses (the *IV crush*). The app shows how big the move has to be,
in either direction, before a straddle, a strangle or a single call or put makes money, and how that
compares with the stock's past earnings moves.

## Inputs and outputs
- **Inputs:** a stock price and call/put prices (typed in, from a dated snapshot in `data/`, or live
  delayed quotes from Yahoo Finance); the earnings date and whether it is before the open (BMO) or
  after the close (AMC); the expiration; strategy (straddle or strangle), long or short, number of
  contracts; the risk-free rate and dividend yield (assumptions); and the scenario: days until we value
  the position and the change in IV (vol points).
- **Outputs:**
  1. *Implied move*: ATM straddle price ÷ stock price (the expected move **to expiration**), break-evens
     at expiration, each leg's IV, the position's cost, delta, gamma, vega (\$ per vol point) and theta
     (\$ per day), a put-call parity check, and a model estimate of the IV crush and of the earnings-day move.
  2. *Payoff*: profit at expiration vs. value right after earnings, with and without the IV crush.
  3. *IV-crush grid*: P&L for every combination of stock move and IV change, plus break-even moves.
  4. *Right direction, still lost*: a single ATM call or put; P&L split into the stock-move (delta and
     gamma), IV (vega) and time (theta) pieces, and the move needed to break even after the crush.
  5. *Implied vs. realized*: past one-day earnings moves (close to close) against today's implied
     earnings-day move (term-structure estimate).

## Data
Every number shown is either observed (from a dated file or live quotes), a model output, or a
labelled assumption/scenario. The default inputs are **hypothetical** and labelled as such on screen.

| File in `data/` | Source | Date and time saved | Terms of use: can it be public? |
|---|---|---|---|
| `yahoo_AVGO-options_2026-12-07.csv` | Yahoo Finance options pages; quotes delayed 15 min; 3 expirations (2026-12-11, 2026-12-18, 2027-01-15), strikes 265–355 | 2026-12-07, 12:19–12:21 PM ET (17:19 UTC) | Not licensed for redistribution (below): kept as a small course test sample |
| `yahoo_AVGO-prices_2026-12-07.csv` | Yahoo Finance historical data: daily closes 2023-12-01 to 2026-12-04, split-adjusted, not dividend-adjusted | 2026-12-07 | Same |
| `yahoo_AVGO-earnings_2026-12-07.csv` | Yahoo Finance earnings calendar; all after the close (AMC), **checked against Broadcom's press releases** for 2025-12-11, 2026-09-02 and the next report, 2026-12-09 | 2026-12-07 | Same |

**Terms of use: a course testing environment, not a data service.** This repository and the deployed
app exist for the MSF 8615 project. The snapshot in `data/` is a small dated sample (one ticker, three
expirations, one trading day) kept so the app's results can be checked and reproduced. It is **not
intended for redistribution**, and the app offers no download of it. Yahoo's
[Terms of Service](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) give no right to
redistribute its content: without written permission, users may not distribute or transmit it (section
2(h)), collect data from the services by automated means (2(d)(9)), or use its data to create a database
or archive (2(d)(10)). We have **not** obtained Yahoo's written permission. If Yahoo or the instructor
asks, we will remove the snapshot from the public repository and run the app on it only locally. The
live mode reads delayed quotes through `yfinance`, an unofficial library that reads Yahoo's pages;
Yahoo often sends no option data to cloud servers, so the demo uses the saved snapshot.

Details, checksums and caveats are in [`data/README.md`](data/README.md). In short: the stock price
(310.53, real time) and the option quotes (delayed 15 minutes) are from slightly different moments, so
the app offers the stock price implied by put-call parity (about 309.31).

- Save a snapshot with `python scripts/save_snapshot.py AVGO` (needs internet; a Codespace or your
  laptop), for local use only.
- Prices used are the **mid** of bid and ask. If there is no valid bid/ask, the last trade is used
  and flagged in the *Quotes used* table.
- Licensed data (Bloomberg, FactSet, Risk.net, WRDS, ...) does not go into this repository or
  into AI tools. Keep it in `data/licensed/` (ignored by git) and run the app on it locally.

## Method
Textbook: Hull, *Options, Futures, and Other Derivatives* (11th ed.): Ch. 15 (Black-Scholes-Merton, the
example in the course template), "The Greek Letters" chapter, and the chapter on trading strategies
involving options (straddles and strangles).
- **Implied move** = (ATM call + ATM put) / S, in the first expiration after earnings. For an ATM
  straddle the price approximately equals the expected absolute move to expiry (exactly, when
  r = 0 and K = S; tested numerically).
- **Break-evens at expiration**: K_put − D and K_call + D, with D = call + put paid per share.
- **Implied volatility** of each option: backed out of its price with Black-Scholes-Merton (bisection).
- **Scenarios**: move the stock by x%, shift every IV by the same number of vol points, take away the
  days that pass, reprice with Black-Scholes-Merton. P&L = new value − cost. At expiry, value = payoff.
- **IV-crush estimate (model)**: two expirations after earnings contain the same earnings-day jump:
  σ₁²T₁ = σ_base²T₁ + s_E² and σ₂²T₂ = σ_base²T₂ + s_E². Solving gives the "normal" volatility
  σ_base (where IV should fall to after the news) and the jump size s_E. Expected |jump| = s_E·√(2/π).
- **Greek attribution**: ΔP&L ≈ Δ·dS + ½Γ·dS² + vega·dσ + θ·dt, shown next to full repricing.
- **Realized moves**: BMO → previous close to close on the earnings date; AMC → close on the earnings
  date to the next close.
- **Units**: \$ per share for prices and strikes; \$ per position (× 100 shares × contracts) for P&L and
  greeks; rates and vols as annual decimals in code (percent on screen); time in calendar days / 365.

## Tests
Run `pytest` (70 tests; GitHub Actions runs them on every push). Each test names its independent reference:
- `tests/test_pricing.py`: Black-Scholes prices match Hull's textbook Ch. 15 example (c = 4.76, p = 0.81);
  put-call parity with and without dividends; call price matches a 1,000,000-path Monte Carlo
  (within 4 standard errors); every greek matches bump-and-reprice finite differences; call and put
  share gamma and vega; implied vol recovers known sigmas; prices below intrinsic value are rejected;
  **Hull's textbook Greek Letters example** (S0 = 49, K = 50, r = 5%, σ = 20%, T = 20 weeks): value \$240,000 per
  100,000 options, delta 0.522, gamma 0.066, vega 12.1, theta −4.31 per year (−0.0118 per day).
  **DerivaGem check** (Task C): implied vol of the AVGO Dec 11 310 call (S = 309.31, K = 310, r = 4%,
  T = 4/365, mid price \$16.50) matches DerivaGem 4.00a's 129.85%.
- `tests/test_earnings.py`: **hand calculations on market data**, the AVGO 310 straddle
  expiring 2026-12-11 from our Yahoo snapshot (S = 310.53, call mid 16.50, put mid 17.05; the mids are
  also recomputed from the file): straddle cost \$3,355, break-evens 276.45 / 343.55, implied move
  10.80%, payoffs at 330 and 300; strangle break-evens by hand; identities (long + short = 0, zero
  move/vol/time = zero P&L, repricing at expiry = payoff); direction checks (IV crush widens the
  break-evens; long P&L rises with IV); the central claim (a call can lose when the stock rises 3%
  if IV falls 60 points); attribution vs. full repricing for a small move; ATM straddle = expected
  absolute move by numerical integration; IV-crush decomposition recovers known inputs; position
  greeks' units (per vol point, per day) by bump-and-reprice; parity-implied stock price (identity, and
  a hand calculation on the AVGO quotes); **the tab ④ example by numerical integration** (no
  Black-Scholes formula): the entry IV reproduces the \$16.50 price, and the call is worth \$11.87
  after +3.6%, −83 vol points and 3 days, so −\$463 per contract.
- `tests/test_realized.py`: BMO/AMC windows on a small **synthetic** price series (hand-checkable,
  weekend skipped); summary statistics by hand; data helpers (mid price, ATM strike, expiry choice,
  BMO/AMC from the announcement time); snapshot save/load round trip; first reaction day skips the
  weekend; snapshot dates in New York time; duplicate earnings dates count once; snapshots sorted by date.
- `tests/test_app.py`: the page runs headless with no errors, shows the hypothetical warning, and
  shows an error (not numbers) when dates are out of order; it runs on the real AVGO snapshot with the
  right dates (earnings 2026-12-09, expiry 2026-12-11, valued 3 days out); a Friday after-close report is
  valued on Monday; a 3-day expiry can be valued at expiry.

**Tolerances.** Closed-form identities: 1e-9. Hull's 2-decimal values: ±0.005. Monte Carlo: 4 standard errors.
**What the tests cannot establish:** that Yahoo's quotes are right or fresh, that Black-Scholes is the
right model for an earnings jump, or that the future IV crush will match the model estimate.

## How to run
In a GitHub Codespace, or in VS Code on your laptop (first follow
[`docs/local-setup.md`](docs/local-setup.md); this also works where Codespaces are blocked):
```
pip install -r requirements.txt
pytest
streamlit run app.py
```

## Limitations
- **Model:** Black-Scholes-Merton with European exercise. Listed US stock options are American; for
  short-dated options with no dividend before expiry the difference is small, but not zero for puts.
- **One IV change for all options.** In reality the crush is larger for the nearest expiration and
  differs by strike (the smile).
- **Mid prices.** Real trades happen near the ask (buying) and the bid (selling); around earnings the
  spread can be several percent of the option price, which the P&L here ignores.
- **The IV-crush estimate is a model**: it assumes the normal volatility is the same in both expirations.
- **Past moves are not a forecast**, and comparing them with *today's* implied move is only a rough
  guide unless the file includes the implied move at each past date.
- Delayed quotes; no transaction costs, margin or early assignment for short positions.
- The first reaction day skips weekends but not exchange holidays.
- Theta and the greek attribution use today's (inflated) IV, so before the event "time decay" and the
  earnings jump are mixed together; the full repricing does not have this problem.
- Each option's IV is floored at 1% after a shift, and the IV solver searches up to 500%.
- Live mode is unreliable on the deployed app: Yahoo rate-limits cloud servers (HTTP 429) and may send
  partial or no option data. The app then shows an error; the saved snapshot always works.
- Live mode takes today's date as the data date, so on a weekend or before the open, time to expiry is
  up to 3 days too short relative to the quotes, and IVs come out too high.
- The earnings date must be after the data date, so a report due later today cannot be modelled.

## AI use
Built with AI assistance (Claude, by Anthropic) under the rules in `AGENTS.md`: formulas in modules,
tests against independent references, every assumption labelled. Every member reviewed the formulas;
details in `AI_LOG.md`.

## Team contributions
| Name | GitHub username | Main contributions |
|---|---|---|
| Liam | liam5311 | Built the app with AI under supervision (`pricing.py`, `earnings.py`, `realized.py`, `data_sources.py`, `app.py`, tests); Task A: AVGO market data snapshot; Task B: greeks checked against Hull's textbook example; Task D: critic review and fixes; demo backup screenshots |
| Temitade | tadeyemi226 | Task C: DerivaGem implied-volatility check (`test_implied_vol_matches_derivagem`) and README Tests entry |
| Sal Scavello | salscavello | Task E: team table, AI log entry, ran the examiner practice with the team and logged the report |

**Own-account commits (rubric criterion 7), for reviewers:**
- Liam (liam5311): [`c491be7` Add AVGO market data snapshot (2026-12-07) and data notes](https://github.com/liam5311/earnings-straddle-simulator/commit/c491be7a3fd0567b141f7b82acc9bb68950d26ab), authored by liam5311 alone.
- Temitade (tadeyemi226): [`47bb0be` Add DerivaGem implied vol check](https://github.com/liam5311/earnings-straddle-simulator/commit/47bb0be7bb325b043edbb93e84b27ed234348cc9), authored by tadeyemi226.
- Sal Scavello (salscavello): [`5bfa2d8` Update README.md (team table and contributions)](https://github.com/liam5311/earnings-straddle-simulator/commit/5bfa2d8552d5811f2e1dce2f8a8434133676d4c9), authored by salscavello.

---

## Files in this repository
| File | Who uses it | What it is for |
|---|---|---|
| `README.md` | You | This page: the question, data, method, checks, limitations and team |
| `TEAM_TASKS.md` | You | Who does which piece before the demo (each member's own commit) |
| `AI_LOG.md` | You | How you used AI, the critic's findings and your fixes, and examiner practice |
| `RUBRIC.md` | You read it | How the app is graded |
| `AGENTS.md` | The agent | Standing rules it reads every session |
| `PLAN.md` | The agent | Notes on the current task |
| `app.py` | Code | The Streamlit page (interface only) |
| `pricing.py` | Code | Black-Scholes prices, greeks, implied vol |
| `earnings.py` | Code | Straddles, strangles, scenarios, IV crush, attribution |
| `realized.py` | Code | Past earnings moves |
| `data_sources.py`, `scripts/save_snapshot.py` | Code | Dated snapshots and live Yahoo quotes |
| `tests/` | Code | The checks |
| `docs/` | You, when needed | Guides: [laptop setup](docs/local-setup.md), [coding agents](docs/agent-setup.md), [Streamlit](docs/streamlit.md), [git as a team](docs/git-and-teamwork.md) |

## Working with agents
All agents read `AGENTS.md`. Two review helpers live in `.github/agents/`:
- `critic`: adversarial review in a new session; cannot edit files; findings go in `AI_LOG.md`
- `examiner`: asks practice questions for the group demo and scores them against `RUBRIC.md`

## Working as a team
See [`docs/git-and-teamwork.md`](docs/git-and-teamwork.md): pull before you start, one owner per
file, push when a piece of work is done.
