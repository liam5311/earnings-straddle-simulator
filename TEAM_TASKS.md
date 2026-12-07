# Team tasks before the demo (Tue Dec 8, room 035)

Rubric criterion 7: **every member needs at least one commit under their own GitHub account** that
adds something the project needs (not an empty or placeholder file). A teammate committing for you
earns 0. Each task below is a real piece of the app, sized for one person. Pick one, put your name
next to it in the team chat, do it, commit it yourself, and check that your username shows up
under **Commits** on GitHub.

Before you start: accept the repository invitation (email or github.com/notifications).
To work: **at home**, open the repo on github.com → **Code → Codespaces → Create codespace on main**.
**On campus** Codespaces are blocked: use VS Code on your laptop, or edit a file directly on
github.com (pencil icon → **Commit changes**). After every change, run `pytest` (or watch the green
check / red X next to your commit on GitHub: Actions runs the tests for you).

---

### Task A: Real market data snapshot (do this TONIGHT: the demo uses it)
Owner: ________
1. In a Codespace (at home) or on your laptop, in the terminal:
   `python scripts/save_snapshot.py AVGO`
   It writes three dated files to `data/` (options, prices, earnings).
2. Open `data/yahoo_AVGO-earnings_<date>.csv`. Check the BMO/AMC label of the last 4 events against
   Broadcom's press releases (investors.broadcom.com). Fix any that are wrong.
3. Confirm the next earnings date (Dec 9, after the close?) on Broadcom's investor-relations page.
4. Fill in the three rows of the **Data** table in `README.md` (file name, source, UTC time from the
   file, and a note on Yahoo's terms of use).
5. `streamlit run app.py` → sidebar → *Saved snapshot* → check that the app loads it.
6. Commit: "Add AVGO options snapshot and data notes". Sync.

### Task B: Textbook check of the greeks
Owner: ________
Our greeks are checked against finite differences (another method), but not yet against a
textbook number. Hull (11th ed.), Ch. 19 works through the greeks of one option.
1. From **your copy of the book** (not from memory, not from an AI): note S0, K, r, sigma, T and the
   delta, gamma, vega and theta Hull reports.
2. Add a test to the end of `tests/test_pricing.py`:
   ```python
   # Hull (11th ed.), Ch. 19, <example/table number>: S0 = ..., K = ..., r = ..., sigma = ..., T = ...
   def test_greeks_match_hull_chapter_19():
       g = bs_greeks("call", S0_value, K_value, r_value, sigma_value, T_value)
       assert g["delta"] == pytest.approx(HULL_DELTA, abs=0.001)
       assert g["gamma"] == pytest.approx(HULL_GAMMA, abs=0.001)
       assert g["vega"] == pytest.approx(HULL_VEGA, abs=0.1)        # per 1.00 change in sigma
       assert g["theta"] == pytest.approx(HULL_THETA, abs=0.01)     # per YEAR (Hull's convention)
   ```
   Watch the units: our `vega` is per 1.00 of volatility and `theta` per year, like Hull's;
   the app divides by 100 and 365 for display. If a number disagrees, find out why before you
   change anything.
3. Run `pytest`, add the test to the **Tests** list in `README.md`, commit, sync.

### Task C: DerivaGem check of an implied volatility
Owner: ________
1. In DerivaGem 4.00a (Brightspace → Course Info): Equity, Black-Scholes European, call,
   S = 100, K = 100, r = 4%, T = 7/365 = 0.019178 years, no dividends, price = 5.20.
   Compute the implied volatility (DerivaGem: "Imply volatility" box).
2. Add a test to `tests/test_pricing.py`:
   ```python
   # DerivaGem 4.00a, Black-Scholes European call: S=100, K=100, r=4%, T=7/365, price 5.20 -> IV = ...%
   def test_implied_vol_matches_derivagem():
       assert implied_vol(5.20, "call", 100, 100, 0.04, 7 / 365) == pytest.approx(DERIVAGEM_IV, abs=0.0005)
   ```
3. Bonus: do the same for one real option from Task A's snapshot.
4. Run `pytest`, add it to the **Tests** list in `README.md`, commit, sync.

### Task D: Critic review and fixes
Owner: ________
1. In VS Code / Codespace: Copilot Chat → **+** (new chat) → agent menu → **critic** →
   "Review this app." (Other tools: "Read .github/agents/critic.agent.md and follow it.")
2. Paste every finding into **AI_LOG.md, section 2** (date, commit reviewed = the short hash from
   `git log -1 --oneline`, finding, severity, what you did, test added).
3. **Check each finding yourself.** Fix the ones that are real (one small commit each, with a test);
   for the others, write why not.
4. Read the **Limitations** in `README.md` and add anything the critic found.

### Task E: Team table, AI log and examiner practice
Owner: ________ (the repo owner can take this one)
1. Fill **Team** at the top of `README.md` and the **Team contributions** table
   (names, GitHub usernames, what each person did).
2. Add your own rows to **AI_LOG.md, section 1** for any AI use (date, who, tool, what you asked,
   what you kept, how you checked it).
3. Run the **examiner** agent (new chat → examiner → "Start"), answer its questions as a team, and
   paste its report into **AI_LOG.md, section 3**.

---

### For the demo (5–7 minutes, everyone presents)
Suggested split:
1. The question and why it matters: the IV crush (tab ① Implied move).
2. A central calculation and its units: implied move and break-evens, tied to the hand-calculation
   test (straddle 17.65 + 20 = 37.65; break-evens 367.35 / 442.65).
3. The IV-crush grid (tab ③): change one input live (contracts, or short instead of long).
4. "Right direction, still lost" (tab ④): the call loses on a +3% move; the bars show why.
5. Evidence and limits: the tests (`pytest`), the critic's findings, and what the model cannot tell you.
Each speaker should be able to answer: *What are the units? How do we know the number is right?
What happens if this input changes? What can't the app tell you?*

Submit on Brightspace: the Streamlit app link and the GitHub repo link.
