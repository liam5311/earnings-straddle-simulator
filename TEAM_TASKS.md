# Team tasks before the demo (Tue Dec 8, 2:30 PM, room 035)

Team of 3. Rubric criterion 7: **every member needs at least one commit under their own GitHub
account** that adds something the project needs (not an empty or placeholder file). A teammate
committing for you earns 0. Check that your username shows up under **Commits** on GitHub.

| Task | Status | Owner |
|---|---|---|
| A. Real market data snapshot (AVGO) and data notes | **Done** (`data/`, commit by liam5311) | Liam |
| B. Textbook check of the greeks (Hull's textbook, Greek Letters example) | **Done** (`tests/test_pricing.py`) | Liam |
| D. Critic review and fixes | **Done** (AI_LOG.md section 2; first pass 11 findings: 7 fixed with a new test, 3 fixed without a new test, 1 partly fixed and documented; second pass 2026-12-08) | Liam |
| C. DerivaGem check of an implied volatility | **Done** (`tests/test_pricing.py`, commit by tadeyemi226) | Temitade |
| E. Team table, AI log rows and examiner practice | **Done** (README team table; AI_LOG.md section 3) | Sal Scavello |

Before you start: accept the repository invitation (email or github.com/notifications).
To work: **at home**, open the repo on github.com → **Code → Codespaces → Create codespace on main**.
**On campus** Codespaces are blocked: use VS Code on your laptop, or edit a file directly on
github.com (pencil icon → **Commit changes**). After every change, check the green check / red X
next to your commit on GitHub (Actions runs all the tests).

---

### Task C: DerivaGem check of an implied volatility (Temitade, done)
1. In DerivaGem 4.00a (Hull's free option calculator, from his website or Brightspace): Equity, Black-Scholes European, call,
   S = 309.31, K = 310, r = 4%, T = 4/365 = 0.010959 years, no dividends, price = 16.50.
   (This is the AVGO 2026-12-11 310 call from our snapshot, at its mid price, with the stock price
   implied by put-call parity; see `data/README.md`.) Compute the implied volatility.
2. On github.com open `tests/test_pricing.py` → pencil icon, and add at the end:
   ```python
   # DerivaGem 4.00a, Black-Scholes European call: S = 309.31, K = 310, r = 4%, T = 4/365,
   # price 16.50 (AVGO 2026-12-11 310 call, mid, from data/yahoo_AVGO-options_2026-12-07.csv) -> IV = ___%
   def test_implied_vol_matches_derivagem():
       assert implied_vol(16.50, "call", 309.31, 310, 0.04, 4 / 365) == pytest.approx(DERIVAGEM_IV, abs=0.001)
   ```
   Replace `DERIVAGEM_IV` with DerivaGem's number as a decimal (e.g. 1.2975 for 129.75%).
3. **Commit changes**, then add one line to the **Tests** list in `README.md` (another commit is fine).
4. Wait for the green check under **Actions**. If it is red, compare the numbers before changing anything.

### Task E: Team table, AI log and examiner practice (Sal)
1. In `README.md`: fill **Team** at the top and the **Team contributions** table
   (names, GitHub usernames, what each person did). Commit.
2. In `AI_LOG.md`, section 1: add a row for any AI use of your own.
3. Run the **examiner** with the whole team (15–20 minutes, ideally tonight). Two ways:
   - **VS Code / Codespace:** Copilot Chat → **+** (new chat) → agent menu → **examiner** → type `Start`.
   - **Any other AI chat (e.g. Claude):** start a new chat, paste the contents of
     `.github/agents/examiner.agent.md`, then say: "Act as this examiner for our repository
     https://github.com/liam5311/earnings-straddle-simulator. Read RUBRIC.md, README.md, AI_LOG.md,
     the code and the tests. Start."
   It asks for the roster, GitHub usernames and the commit being reviewed (the short hash on the repo's
   main page), then asks 4–6 questions **one at a time**. Every member answers at least one, **in your own
   words**: it does not accept "the AI did it". At the end it writes a report.
4. Paste the report into **AI_LOG.md, section 3** and commit.

---

### For the demo (5–7 minutes, everyone presents)
Suggested split for three people, using the **Saved snapshot** (AVGO, 2026-12-07):
1. **Person 1: the question and the market's price.** Tab ① Implied move: the Dec 11 straddle costs
   \$33.55, so the market prices a ±10.8% move to expiration. The term-structure split says normal
   volatility ~47% plus an earnings-day jump (expected absolute size ~10%, standard deviation ~12.7%). After the report, IV should fall from ~130% toward ~47%.
2. **Person 2: the trap.** Tab ④: buy the 310 call; AVGO rises 3.6%, the right direction; the IV crush
   (vega) and 3 days of theta outweigh the stock move and the call loses ~\$460. Then tab ③: the grid,
   and change one input live (short instead of long, or a strangle).
3. **Person 3: evidence and limits.** Tab ⑤: AVGO's last 12 reports moved 9.3% on average; 42% beat
   today's estimate. Then the checks: 70 tests (Hull's textbook examples, hand calculations on the AVGO quotes, Monte Carlo,
   finite differences), the critic's 11 findings, the put-call parity check that caught the 15-minute quote delay,
   and what the model cannot tell you (Limitations in README).
Each speaker should be able to answer: *What are the units? How do we know the number is right?
What happens if this input changes? What can't the app tell you?*

**Backup:** `docs/demo-backup-screenshots.pdf` has every tab on the AVGO snapshot, with captions. Download it
to your laptop tonight in case the Wi-Fi fails.

Submit on Brightspace: the Streamlit app link and the GitHub repo link.
