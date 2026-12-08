"""Earnings straddle & strangle simulator (MSF 8615 team app).

Question: why can an option lose money even when the stock moves the way you predicted?

User interface only: every number comes from pricing.py, earnings.py, realized.py and
data_sources.py. Run with:  streamlit run app.py   (see docs/streamlit.md)
"""
from __future__ import annotations

from datetime import timedelta

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import earnings as E
from data_sources import (
    first_expiry_after, list_snapshots, load_events, load_option_snapshot, load_prices,
    nearest_strike, quote_mid, snapshot_date,
)
from realized import compare_with_implied, first_reaction_day, realized_moves

st.set_page_config(page_title="Earnings Straddle Simulator", page_icon="📉", layout="wide")

BLUE, ORANGE, RED, GRAY = "#257de0", "#f47230", "#ec4647", "#888888"


def usd(x: float, dp: int = 2) -> str:
    """Dollar amount for markdown text (escaped: Streamlit treats $...$ as math)."""
    sign = "−" if x < 0 else ""
    return f"{sign}\\${abs(x):,.{dp}f}"


def money(x: float, dp: int = 0) -> str:
    """Dollar amount for st.metric values (plain text, not markdown)."""
    return f"{'−' if x < 0 else ''}${abs(x):,.{dp}f}"


def pct(x: float, dp: int = 1) -> str:
    return f"{x * 100:+.{dp}f}%"


@st.cache_data(ttl=900, show_spinner="Downloading delayed quotes from Yahoo Finance…")
def get_live(ticker: str) -> dict:
    from data_sources import fetch_live
    return fetch_live(ticker)


# ============================================================== sidebar: market data ========
st.sidebar.header("1 · Market data")
source = st.sidebar.radio(
    "Where do the option prices come from?",
    ["Hypothetical example", "Saved snapshot (data/ folder)", "Live delayed quotes (Yahoo Finance)"],
    help="Hypothetical numbers are for learning only. Snapshots are dated files saved in the repo. "
         "Live quotes are delayed about 15 minutes and are not saved. Yahoo often sends no option data "
         "to cloud servers, so the saved snapshot is the reliable choice.",
)

chain = None          # option quotes, one row per contract (columns as in data_sources.OPTION_COLUMNS)
closes = None         # daily closes for the realized-move tab
events = None         # past earnings dates for the realized-move tab
next_earn = None      # (date, timing) if the data source knows it
ticker = "HYPO"

if source == "Hypothetical example":
    as_of = pd.Timestamp.now(tz="America/New_York").date()  # exchange time, not the server clock
    spot = st.sidebar.number_input("Stock price S (\\$)", value=100.0, min_value=0.01, step=0.5)
    data_label = "HYPOTHETICAL inputs typed into the app (not market data)"
elif source == "Saved snapshot (data/ folder)":
    files = list_snapshots("options")
    if not files:
        st.sidebar.error("No options snapshot in data/. Run `python scripts/save_snapshot.py TICKER` "
                         "in a Codespace or on your laptop, then commit the files.")
        st.stop()
    path = st.sidebar.selectbox("Snapshot file", files, format_func=lambda p: p.name)
    chain = load_option_snapshot(path)
    ticker = str(chain["ticker"].iloc[0])
    spot = float(chain["spot"].iloc[0])
    stamp = str(chain["snapshot_utc"].iloc[0])
    as_of = snapshot_date(stamp)  # New York trading date (critic finding 1)
    data_label = f"Snapshot `{path.name}` (Yahoo Finance delayed quotes, saved {stamp})"
    stem = path.name.split("-options_")[0]
    day = path.name.split("-options_")[1]
    pfile, efile = path.parent / f"{stem}-prices_{day}", path.parent / f"{stem}-earnings_{day}"
    if pfile.exists():
        closes = load_prices(pfile)
    if efile.exists():
        events = load_events(efile)
        upcoming = events[events["date"].dt.date > as_of]
        if not upcoming.empty:
            next_earn = (upcoming["date"].iloc[0], str(upcoming["timing"].iloc[0]).upper())
else:
    ticker = st.sidebar.text_input("Ticker", value="AVGO").strip().upper()
    if not st.sidebar.button("Get quotes", type="primary") and "live_ticker" not in st.session_state:
        st.info("Type a ticker in the sidebar and click **Get quotes**. Pick a company that reports "
                "earnings within the next few weeks.")
        st.stop()
    st.session_state["live_ticker"] = ticker
    try:
        live = get_live(ticker)
    except Exception as exc:  # network, unknown ticker, Yahoo rate limit
        st.error(f"Could not download {ticker} from Yahoo Finance: {exc}. "
                 "Try again in a minute, or use a saved snapshot.")
        st.stop()
    chain, closes, events, next_earn = live["options"], live["closes"], live["events"], live["next_earnings"]
    spot = live["spot"]
    as_of = pd.Timestamp.now(tz="America/New_York").date()  # exchange time, not the server clock
    data_label = (f"Yahoo Finance delayed quotes for {ticker}, downloaded {live['snapshot_utc']}. "
                  "Spot = latest price in Yahoo's daily history (intraday while the market is open).")

# ============================================================== sidebar: the trade ==========
st.sidebar.header("2 · The trade")
# no known date: two business days ahead (a placeholder, never a weekend)
default_earn = next_earn[0].date() if next_earn else (pd.Timestamp(as_of) + pd.offsets.BDay(2)).date()
earn_date = st.sidebar.date_input("Earnings date", value=default_earn,
                                  help="From the company's investor-relations page. Check it.")
timing_default = 1 if (next_earn and next_earn[1] == "AMC") or not next_earn else 0
timing = st.sidebar.radio("Announced", ["BMO", "AMC"], index=timing_default, horizontal=True,
                          help="BMO = before market open; AMC = after market close.")

if chain is not None:
    expiries = sorted(chain["expiry"].unique())
    try:
        exp_default = first_expiry_after(expiries, earn_date)
    except ValueError:
        got = ", ".join(str(e) for e in expiries[:8]) or "none"
        hint = ("Yahoo often rate-limits cloud servers and sends partial data: use the Saved snapshot."
                if source.startswith("Live") else "Pick another date or ticker.")
        st.error(f"No expiration in this data is after the earnings date ({earn_date}). "
                 f"Expirations received: {got}. {hint}")
        st.stop()
    expiry = st.sidebar.selectbox("Expiration", [e for e in expiries if pd.Timestamp(e).date() > earn_date],
                                  help="Default: the first expiration after the earnings date.")
    expiry_date = pd.Timestamp(expiry).date()
else:
    # first Friday strictly after the first reaction day, so the position is valued before expiry
    rd = first_reaction_day(earn_date, timing)
    first_friday = rd + timedelta(days=(4 - rd.weekday()) % 7 or 7)
    expiry_date = st.sidebar.date_input("Expiration", value=first_friday,
                                        help="Default: the first Friday after the first trading reaction to earnings.")

strategy = st.sidebar.selectbox("Strategy", ["Straddle", "Strangle"],
                                help="Straddle: call + put at the same strike. Strangle: OTM put + OTM call.")
side = st.sidebar.radio("Side", ["Long (buy)", "Short (sell)"], horizontal=True)
contracts = st.sidebar.number_input("Contracts", value=1, min_value=1, max_value=1000, step=1)
qty = int(contracts) if side.startswith("Long") else -int(contracts)
r = st.sidebar.number_input("Risk-free rate r (% per year)", value=4.0, step=0.25,
                            help="ASSUMPTION. Use a T-bill yield for the same maturity.") / 100
q = st.sidebar.number_input("Dividend yield q (% per year)", value=0.0, min_value=0.0, step=0.25,
                            help="ASSUMPTION. Continuous yield; 0 if no dividend before expiry.") / 100

# ---------- validate dates
if not as_of < earn_date < expiry_date:
    st.error(f"Dates must be in order: data date ({as_of}) < earnings date ({earn_date}) < "
             f"expiration ({expiry_date}). This simulator is for an earnings date still ahead.")
    st.stop()
days_to_exp = (expiry_date - as_of).days  # integer calendar days (critic finding 3)
T0 = days_to_exp / 365
reaction_day = first_reaction_day(earn_date, timing)  # skips weekends (critic finding 2)
days_to_reaction = (reaction_day - as_of).days

# ============================================================== prices of the legs ==========
quotes_used = []  # rows for the "prices used" table


def chain_price(kind: str, strike: float) -> float:
    row = chain[(chain["expiry"] == expiry) & (chain["kind"] == kind) & (chain["strike"] == strike)]
    if row.empty:
        raise ValueError(f"no {kind} quote at strike {strike}")
    o = row.iloc[0]
    px, how = quote_mid(o["bid"], o["ask"], o["last"])
    quotes_used.append({"option": f"{kind} {strike:g}", "bid": o["bid"], "ask": o["ask"], "last": o["last"],
                        "price used": px, "basis": how,
                        "bid-ask spread % of price": (o["ask"] - o["bid"]) / px if px else np.nan})
    return px


st.sidebar.header("3 · Option prices")
try:
    if chain is not None:
        strikes = sorted(chain[chain["expiry"] == expiry]["strike"].unique())
        K_atm = nearest_strike(strikes, spot)
        atm_call, atm_put = chain_price("call", K_atm), chain_price("put", K_atm)
        st.sidebar.caption(f"At-the-money strike: {K_atm:g}. Prices are the mid of bid and ask.")
    else:
        K_atm = st.sidebar.number_input("At-the-money strike K", value=float(round(spot)), min_value=0.01)
        atm_call = st.sidebar.number_input("ATM call price (\\$ per share)", value=5.20, min_value=0.01, step=0.05)
        atm_put = st.sidebar.number_input("ATM put price (\\$ per share)", value=5.12, min_value=0.01, step=0.05,
                                  help="Default 5.12 keeps the hypothetical call and put close to put-call parity.")
    S_par = E.parity_spot(atm_call, atm_put, K_atm, r, T0, q)
    if chain is not None and st.sidebar.checkbox(
            f"Use the stock price implied by the options (\\${S_par:,.2f})",
            help="Put-call parity on the ATM call and put. Yahoo's option quotes are delayed 15 minutes, so "
                 "the parity price is on the same clock as the option prices. Off: the quoted stock price."):
        spot = S_par
    move_imp = E.implied_move(atm_call, atm_put, spot)

    if strategy == "Straddle":
        K_put = K_call = K_atm
        call_px, put_px = atm_call, atm_put
        legs = E.straddle(spot, K_atm, call_px, put_px, r, T0, q, qty)
    else:
        if chain is not None:
            above = [k for k in strikes if k > spot]
            below = [k for k in strikes if k < spot][::-1]  # nearest first
            if not above or not below:
                raise ValueError("this expiration has no strikes on both sides of the stock price")
            # default: strikes near spot x (1 +/- half the implied move)
            kc = nearest_strike(above, spot * (1 + move_imp / 2))
            kp = nearest_strike(below, spot * (1 - move_imp / 2))
            K_call = st.sidebar.selectbox("Call strike (above spot)", above, index=above.index(kc))
            K_put = st.sidebar.selectbox("Put strike (below spot)", below, index=below.index(kp))
            call_px, put_px = chain_price("call", K_call), chain_price("put", K_put)
        else:
            K_call = st.sidebar.number_input("Call strike", value=float(round(spot * 1.05)), min_value=0.01)
            K_put = st.sidebar.number_input("Put strike", value=float(round(spot * 0.95)), min_value=0.01)
            call_px = st.sidebar.number_input("OTM call price (\\$ per share)", value=2.40, min_value=0.01, step=0.05)
            put_px = st.sidebar.number_input("OTM put price (\\$ per share)", value=2.10, min_value=0.01, step=0.05)
        if not K_put < K_call:
            raise ValueError("the strangle's put strike must be below its call strike")
        legs = E.strangle(spot, K_put, K_call, call_px, put_px, r, T0, q, qty)
    atm_call_leg = E.make_leg("call", K_atm, atm_call, spot, r, T0, q, 1)
    atm_put_leg = E.make_leg("put", K_atm, atm_put, spot, r, T0, q, 1)
except ValueError as exc:
    st.error(f"These prices can't be used: {exc}. Check the strikes, prices and dates.")
    st.stop()

# post-earnings IV suggestion (a model estimate from the IV term structure)
atm_iv = (atm_call_leg.iv + atm_put_leg.iv) / 2
later_iv, later_T, later_label = None, None, None
if chain is not None:
    later = [e for e in expiries if pd.Timestamp(e).date() > expiry_date]
    if later:
        e2 = later[min(len(later) - 1, 2)]  # about 3 expirations later, so T2 - T1 is not tiny
        later_T = (pd.Timestamp(e2).date() - as_of).days / 365
        try:
            k2 = nearest_strike(chain[chain["expiry"] == e2]["strike"], spot)
            rows2 = chain[(chain["expiry"] == e2) & (chain["strike"] == k2)].set_index("kind")
            ivs2 = [E.make_leg(kd, k2, quote_mid(rows2.loc[kd, "bid"], rows2.loc[kd, "ask"], rows2.loc[kd, "last"])[0],
                               spot, r, later_T, q).iv for kd in ("call", "put")]
            later_iv, later_label = sum(ivs2) / 2, f"ATM IV of the {e2} expiration (from the data)"
        except (ValueError, KeyError):
            later_iv = None
if later_iv is None:
    st.sidebar.caption("For the IV-crush estimate: the IV of a later expiration with no earnings in between.")
    later_iv = st.sidebar.number_input("Later-expiration IV (%)", value=50.0, min_value=1.0, step=1.0,
                                       help="ASSUMPTION unless copied from a quote screen.") / 100
    later_days = st.sidebar.number_input("Its days to expiration", value=max(35, days_to_exp + 21),
                                         min_value=days_to_exp + 1, step=1)
    later_T, later_label = later_days / 365, "later-expiration IV typed in the sidebar"
try:
    ts = E.term_structure_event(atm_iv, T0, later_iv, later_T)
    iv_after_model, crush_suggest = ts["base_vol"], ts["base_vol"] - atm_iv
except ValueError as exc:
    ts, iv_after_model, crush_suggest, ts_error = None, None, -0.5 * atm_iv, str(exc)

# ============================================================== sidebar: scenario ===========
st.sidebar.header("4 · Scenario after earnings")
st.sidebar.caption("SCENARIO inputs: what-ifs, not forecasts.")
days_after = st.sidebar.slider("Days from now until we value the position", 0, days_to_exp,
                               value=min(max(days_to_reaction, 1), days_to_exp),
                               help="Default: the close of the first trading reaction to earnings.")
crush_default = int(round(crush_suggest * 100))
crush_pts = st.sidebar.slider("Change in implied volatility (vol points)", min(-100, crush_default), 30,
                              value=crush_default,
                              help="−40 means IV falls from, say, 90% to 50%. Default: the model "
                                   "estimate of the IV crush (Method tab).")
vol_shift = crush_pts / 100

# ============================================================== header ======================
st.title("📉 Earnings straddle & strangle simulator")
st.markdown("**Why can an option lose money even when the stock moves the way you predicted?** "
            "Before earnings, option prices include the expected jump. After the news, implied "
            "volatility collapses (the *IV crush*), so the move has to beat what the market already charged.")
st.caption(f"Data: {data_label}. Data date: {as_of}. Earnings {earn_date} ({timing}); "
           f"expiration {expiry_date} ({(expiry_date - as_of).days} calendar days). "
           f"Model: Black-Scholes-Merton, European exercise.")
if days_after >= days_to_exp:
    st.warning("**Valued at expiration.** The scenario date is the expiration date, so every option is worth its "
               "payoff and the IV change has no effect. Pick a later expiration, or fewer days in the sidebar, "
               "to see the IV crush.")
if source.startswith("Saved") and not next_earn:
    st.warning("This snapshot has no upcoming earnings date in its earnings file, so the date in the sidebar "
               "is a placeholder. Set the real date from the company's investor-relations page.")
if source == "Hypothetical example":
    st.warning("**Hypothetical example.** The default prices are made up for teaching. Choose "
               "*Saved snapshot* or *Live delayed quotes* in the sidebar for real market prices.")

tabs = st.tabs(["① Implied move", "② Payoff", "③ IV-crush grid", "④ Right direction, still lost",
                "⑤ Implied vs. realized", "Method & checks"])

# ============================================================== ① implied move ==============
with tabs[0]:
    st.subheader(f"Expected move to expiration: ±{move_imp * 100:.1f}%")
    c = st.columns(4)
    c[0].metric("Stock price", f"${spot:,.2f}")
    c[1].metric(f"ATM straddle (K = {K_atm:g})", f"${atm_call + atm_put:,.2f}",
                help="Call + put at the strike nearest the stock price, per share.")
    c[2].metric(f"Implied move (±\\${move_imp * spot:,.2f})", f"±{move_imp * 100:.2f}%")
    c[3].metric("ATM implied volatility", f"{atm_iv * 100:.1f}%",
                help="Average of the call and put IVs, backed out of their prices with Black-Scholes.")
    st.markdown(
        f"The at-the-money straddle costs {usd(atm_call + atm_put)} per share, so a buyer needs the stock "
        f"to finish beyond {usd(K_atm - atm_call - atm_put)} or {usd(K_atm + atm_call + atm_put)} at "
        f"expiration just to get the money back. That ±{move_imp * 100:.1f}% is the market's expected absolute "
        f"move **to expiration** (the straddle price ≈ the expected absolute move). It includes ordinary day-to-day "
        f"movement as well as the earnings jump; the box below separates the two.")

    st.markdown(f"#### Your position: {side.split()[0].lower()} {abs(qty)} {strategy.lower()}"
                f"{'s' if abs(qty) > 1 else ''}")
    legs_df = pd.DataFrame([{"option": f"{l.kind} {l.strike:g}", "contracts": l.qty, "price per share": l.premium,
                             "implied vol": l.iv, "$ per position": l.qty * l.premium * E.MULTIPLIER} for l in legs])
    st.dataframe(legs_df, hide_index=True, column_config={
        "price per share": st.column_config.NumberColumn(format="$%.2f"),
        "implied vol": st.column_config.NumberColumn(format="percent"),
        "$ per position": st.column_config.NumberColumn(format="$%,.0f")})
    cost = E.entry_cost(legs)
    lo_be, hi_be = E.straddle_strangle_breakevens(K_put, K_call, call_px, put_px)
    g = E.position_greeks(legs, spot, r, T0, q)
    c = st.columns(4)
    c[0].metric("Cost (debit +, credit −)", money(cost))
    c[1].metric("Break-evens at expiration", f"{lo_be:,.0f} / {hi_be:,.0f}",
                help=f"{lo_be:,.2f} ({lo_be / spot - 1:+.1%}) and {hi_be:,.2f} ({hi_be / spot - 1:+.1%})")
    c[2].metric("Vega (\\$ per vol point)", money(g["vega_per_pt"]),
                help="Change in the position's value if implied vol moves 1 point (e.g. 80% → 81%).")
    c[3].metric("Theta (\\$ per day)", money(g["theta_per_day"]),
                help="Value lost (long) or earned (short) per calendar day, all else equal.")
    iv_gap = atm_call_leg.iv - atm_put_leg.iv
    if abs(iv_gap) > 0.05:
        st.warning(f"**Check:** the ATM call and put imply different volatilities ({atm_call_leg.iv:.1%} vs "
                   f"{atm_put_leg.iv:.1%}). Under put-call parity they should match. Here the option prices imply "
                   f"a stock price of {usd(S_par)} against {usd(spot)} used, which usually means the stock price "
                   "and the option quotes are from different moments (Yahoo delays option quotes 15 minutes), "
                   "or the quotes are wide. Try the parity box in the sidebar.")
    st.caption(f"Break-evens: {usd(lo_be)} ({lo_be / spot - 1:+.1%}) and {usd(hi_be)} ({hi_be / spot - 1:+.1%}). "
               f"Delta {g['delta']:,.1f} shares-equivalent, gamma {g['gamma']:,.2f} per \\$1. "
               "Greeks are for the whole position (contracts × 100 shares).")
    if quotes_used:
        with st.expander("Quotes used (bid, ask, mid)"):
            st.dataframe(pd.DataFrame(quotes_used).drop_duplicates("option"), hide_index=True, column_config={
                "bid-ask spread % of price": st.column_config.NumberColumn(format="percent"),
                "price used": st.column_config.NumberColumn(format="$%.2f")})
            st.caption("Wide spreads mean the mid is uncertain: you buy near the ask and sell near the bid.")
    if ts is not None:
        st.info(f"**Model estimate of the IV crush** (term structure, Method tab): comparing this expiration's "
                f"ATM IV ({atm_iv:.0%}) with the {later_label} ({later_iv:.0%}) splits the variance into normal "
                f"volatility of about **{iv_after_model:.0%}** and an earnings-day jump with a standard deviation of "
                f"{ts['event_std']:.1%} (expected absolute move {ts['event_move']:.1%}). Once earnings are out, IV "
                f"should fall toward {iv_after_model:.0%}: a change of **{crush_suggest * 100:+.0f} vol points**, "
                "the sidebar default. MODEL ESTIMATE, not an observed price.")
    else:
        st.info(f"The term-structure crush estimate does not work for these inputs ({ts_error}). "
                "The sidebar default is a 50% drop in IV; set it yourself.")

# ============================================================== ② payoff ====================
with tabs[1]:
    st.subheader("Profit at expiration vs. value right after earnings")
    st_grid = np.linspace(spot * 0.7, spot * 1.3, 241)
    at_exp = E.profit_at_expiry(legs, st_grid)
    after = [E.scenario_pnl(legs, spot, s / spot - 1, vol_shift, days_after, r, T0, q) for s in st_grid]
    no_crush = [E.scenario_pnl(legs, spot, s / spot - 1, 0.0, days_after, r, T0, q) for s in st_grid]
    lab_after = f"After {days_after} day(s), IV {crush_pts:+d} pts"
    lab_nc = f"After {days_after} day(s), no IV change"
    df = pd.DataFrame({"Stock price": np.tile(st_grid, 3),
                       "P&L ($)": np.concatenate([at_exp, after, no_crush]),
                       "Curve": ["At expiration"] * len(st_grid) + [lab_after] * len(st_grid) + [lab_nc] * len(st_grid)})
    color = alt.Color("Curve:N", scale=alt.Scale(domain=["At expiration", lab_after, lab_nc],
                                                 range=[BLUE, ORANGE, GRAY]),
                      legend=alt.Legend(orient="top", title=None))
    lines = alt.Chart(df).mark_line(strokeWidth=2).encode(
        x=alt.X("Stock price:Q", scale=alt.Scale(zero=False), title="Stock price ($)"),
        y=alt.Y("P&L ($):Q", title="Profit / loss of the position ($)"),
        color=color,
        strokeDash=alt.condition(alt.datum.Curve == lab_nc, alt.value([4, 4]), alt.value([1, 0])),
        tooltip=[alt.Tooltip("Curve:N"), alt.Tooltip("Stock price:Q", format="$,.2f"),
                 alt.Tooltip("P&L ($):Q", format="$,.0f")])
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#999").encode(y="y:Q")
    now = alt.Chart(pd.DataFrame({"x": [spot]})).mark_rule(color="#999", strokeDash=[2, 3]).encode(x="x:Q")
    st.altair_chart((zero + now + lines).properties(height=420), width="stretch")
    roots = E.breakeven_moves(legs, spot, vol_shift, days_after, r, T0, q)
    roots_txt = " and ".join(pct(m) for m in roots) if roots else "none within ±60%"
    st.markdown(f"**Blue:** held to expiration, the position breaks even at {usd(lo_be)} and {usd(hi_be)}. "
                f"**Orange:** valued {days_after} day(s) from now with IV {crush_pts:+d} points, it breaks even "
                f"at a stock move of {roots_txt}. **Gray dashed:** the same day with no IV change: the gap "
                f"between gray and orange is what the IV crush costs.")

# ============================================================== ③ grid ======================
with tabs[2]:
    st.subheader("P&L for every combination of stock move and IV change")
    # 21 columns with a round step (1%, 2%, 2.5%, 3% or 4%) covering about 2.5x the implied move
    step = min([0.01, 0.02, 0.025, 0.03, 0.04], key=lambda s_: abs(s_ * 10 - min(0.4, 2.5 * move_imp)))
    moves = np.round(np.arange(-10, 11) * step, 4)
    # rows every 10 vol points from the chosen scenario (or -60, if smaller) to +10, plus the chosen scenario itself
    lo_row = min(-0.6, np.floor(vol_shift * 10) / 10)
    shifts = np.unique(np.round(np.append(np.arange(lo_row, 0.11, 0.1), vol_shift), 2))
    min_iv = min(leg.iv for leg in legs)
    # keep rows where every leg stays above the 1% floor, and always the row chosen in the sidebar
    shifts = shifts[(min_iv + shifts > 0.02) | np.isclose(shifts, vol_shift)]
    grid = E.pnl_grid(legs, spot, moves, shifts, days_after, r, T0, q)
    long_df = grid.reset_index().melt(id_vars="vol_shift", var_name="move", value_name="pnl")
    mlabel = lambda m: "0%" if abs(m) < 1e-12 else f"{m * 100:+.{0 if step != 0.025 else 1}f}%"  # noqa: E731
    long_df["Stock move"] = long_df["move"].astype(float).map(mlabel)
    long_df["IV change"] = long_df["vol_shift"].map(lambda v: "0 pts" if abs(v) < 1e-9 else f"{v * 100:+.0f} pts")
    lim = float(np.abs(long_df["pnl"]).max()) or 1.0
    heat = alt.Chart(long_df).mark_rect(stroke="white", strokeWidth=2).encode(
        x=alt.X("Stock move:N", sort=[mlabel(m) for m in moves], title="Stock move after earnings"),
        y=alt.Y("IV change:N", sort=["0 pts" if abs(v) < 1e-9 else f"{v * 100:+.0f} pts" for v in shifts[::-1]], title="Change in implied vol"),
        color=alt.Color("pnl:Q", title="P&L ($)",
                        scale=alt.Scale(domain=[-lim, 0, lim], range=[RED, "#efefef", BLUE])),
        tooltip=[alt.Tooltip("Stock move:N"), alt.Tooltip("IV change:N"), alt.Tooltip("pnl:Q", title="P&L", format="$,.0f")])
    text = heat.mark_text(fontSize=10).encode(text=alt.Text("pnl:Q", format=",.0f"), color=alt.value("#191919"))
    st.altair_chart((heat + text).properties(height=360), width="stretch")
    st.caption(f"Valued {days_after} day(s) from now. Blue = gain, red = loss, in \\$ for the whole position. "
               f"Every cell is a SCENARIO. The implied move is ±{move_imp * 100:.1f}%. The {crush_pts:+d} pts row is "
               "the IV change chosen in the sidebar."
               + (" At that change some IVs hit the 1% floor, so they are priced at 1%." if min_iv + vol_shift <= E.MIN_VOL else ""))
    if st.toggle("Show as a table"):
        tbl = grid.copy()
        tbl.index = ["0 pts" if abs(v) < 1e-9 else f"{v * 100:+.0f} pts" for v in tbl.index]
        tbl.columns = [mlabel(m) for m in tbl.columns]
        st.dataframe(tbl.round(0))
    be0 = E.breakeven_moves(legs, spot, 0.0, days_after, r, T0, q)
    bec = E.breakeven_moves(legs, spot, vol_shift, days_after, r, T0, q)
    fmt = lambda xs: " / ".join(pct(x) for x in xs) or "none in ±60%"  # noqa: E731
    st.markdown(f"Break-even stock moves {days_after} day(s) from now: **{fmt(be0)}** with no IV change, "
                f"**{fmt(bec)}** with IV {crush_pts:+d} points.")

# ============================================================== ④ the trap ==================
with tabs[3]:
    st.subheader("You called the direction right. Why did the option lose?")
    c1, c2 = st.columns([1, 2])
    with c1:
        view = st.radio("Your prediction", ["Stock goes UP → buy the ATM call", "Stock goes DOWN → buy the ATM put"])
        up = view.startswith("Stock goes UP")
        size = st.slider("How far it actually moves (%)", 0.0, 30.0, value=round(min(20.0, move_imp * 100 / 3), 1),
                         step=0.1, help="Default: a third of the implied move: right direction, smaller than priced.")
        move = size / 100 if up else -size / 100
    leg = atm_call_leg if up else atm_put_leg
    single = [leg]
    attr = E.pnl_attribution(single, spot, move, vol_shift, days_after, r, T0, q)
    pnl = attr["full_reprice"]
    need = [m for m in E.breakeven_moves(single, spot, vol_shift, days_after, r, T0, q) if (m > 0) == up]
    with c1:
        st.metric(f"P&L on 1 {leg.kind} ({pnl / (leg.premium * 100):+.0%} of the premium)", money(pnl))
        if need:
            st.markdown(f"To break even after the IV change, the stock must move **{pct(need[0])}**.")
    with c2:
        parts = pd.DataFrame({"Piece": ["Stock move (delta + gamma)", "IV change (vega)", "Time (theta)",
                                        "Other (approximation error)"],
                              "$": [attr["delta"] + attr["gamma"], attr["vega"], attr["theta"], attr["residual"]]})
        parts["sign"] = np.where(parts["$"] >= 0, "gain", "loss")
        bars = alt.Chart(parts).mark_bar(cornerRadius=4).encode(
            y=alt.Y("Piece:N", sort=None, title=None, axis=alt.Axis(labelLimit=260)), x=alt.X("$:Q", title="Contribution to P&L ($)"),
            color=alt.Color("sign:N", scale=alt.Scale(domain=["gain", "loss"], range=[BLUE, RED]), legend=None),
            tooltip=[alt.Tooltip("Piece:N"), alt.Tooltip("$:Q", format="$,.0f")])
        st.altair_chart((bars + alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#999").encode(x="x:Q"))
                        .properties(height=220), width="stretch")
    sizes = np.linspace(0, max(0.3, 2 * move_imp), 121)
    sgn = 1 if up else -1
    curve = pd.DataFrame({
        "Move in your direction": np.tile(sizes, 2),
        "P&L ($)": [E.scenario_pnl(single, spot, sgn * m, vs, days_after, r, T0, q)
                    for vs in (vol_shift, 0.0) for m in sizes],
        "Case": [f"IV {crush_pts:+d} pts (crush)"] * len(sizes) + ["IV unchanged"] * len(sizes)})
    chart = alt.Chart(curve).mark_line(strokeWidth=2).encode(
        x=alt.X("Move in your direction:Q", axis=alt.Axis(format="%"), title=f"Stock move {'up' if up else 'down'}"),
        y=alt.Y("P&L ($):Q", title=f"P&L of 1 {leg.kind} ($)"),
        color=alt.Color("Case:N", scale=alt.Scale(domain=[f"IV {crush_pts:+d} pts (crush)", "IV unchanged"],
                                                  range=[ORANGE, GRAY]), legend=alt.Legend(orient="top", title=None)),
        tooltip=["Case:N", alt.Tooltip("Move in your direction:Q", format=".1%"), alt.Tooltip("P&L ($):Q", format="$,.0f")])
    dot = alt.Chart(pd.DataFrame({"x": [abs(move)], "y": [pnl]})).mark_point(size=90, filled=True, color="#191919").encode(x="x:Q", y="y:Q")
    st.altair_chart((alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#999").encode(y="y:Q") + chart + dot)
                    .properties(height=280), width="stretch")
    st.caption(f"Valued {days_after} day(s) from now. Every point where the orange line is below zero is a "
               "correct directional call that still lost money. The dot is the move chosen above.")
    verdict = "lost money" if pnl < 0 else "made money"
    st.markdown(
        f"You paid {usd(leg.premium * 100, 0)} for one {leg.kind} at {leg.iv * 100:.0f}% implied vol. The stock moved "
        f"{pct(move)} your way, worth about {usd(attr['delta'] + attr['gamma'], 0)}. But implied vol changed "
        f"{crush_pts:+d} points, worth {usd(attr['vega'], 0)}, and {days_after} day(s) passed, worth "
        f"{usd(attr['theta'], 0)}. Full repricing: the option **{verdict}** ({usd(pnl, 0)}). The pieces are a "
        "greek (Taylor) approximation; the last bar is the gap to full repricing, which grows with the move.")

# ============================================================== ⑤ implied vs realized =======
with tabs[4]:
    if ts is not None:
        cmp_move, cmp_label = ts["event_move"], "today's implied earnings-day move"
    else:
        cmp_move, cmp_label = move_imp, "today's implied move to expiry"
    st.subheader(f"Is ±{cmp_move * 100:.1f}% a lot? Compare with past earnings moves")
    st.caption(f"Past moves are one-day reactions, so they are compared with {cmp_label} "
               + ("(term-structure estimate, tab ①), not the straddle's move to expiry, which also includes "
                  "ordinary movement." if ts is not None else "(the term-structure estimate was not available)."))
    with st.expander("Use your own files instead (CSV)"):
        up_p = st.file_uploader("Daily closes: columns date, close", type="csv")
        up_e = st.file_uploader("Earnings dates: columns date, timing (BMO/AMC), optional implied_move (decimal)",
                                type="csv")
        try:
            if up_p is not None:
                closes = load_prices(up_p)
            if up_e is not None:
                events = load_events(up_e)
        except (ValueError, KeyError) as exc:
            st.error(f"Could not read the file: {exc}")
    if closes is None or events is None or len(events) == 0:
        st.info("No price history or earnings dates for this data source. Use a saved snapshot, live quotes, "
                "or upload two CSVs above. Each event needs a BMO/AMC label from the company's press release.")
    else:
        hist = realized_moves(closes, events)
        if hist.empty:
            st.warning("The price history does not cover any of the earnings dates.")
        else:
            stats = compare_with_implied(hist["abs_move"], cmp_move)
            c = st.columns(4)
            c[0].metric("Past events", stats["n"])
            c[1].metric("Average absolute move", f"{stats['mean_abs'] * 100:.1f}%")
            c[2].metric("Median absolute move", f"{stats['median_abs'] * 100:.1f}%")
            c[3].metric("Moved more than today's estimate", f"{stats['share_exceeding'] * 100:.0f}%",
                        help="Share of past events whose absolute one-day move beat today's estimate.")
            hist["label"] = hist["date"].dt.strftime("%Y-%m-%d")
            hist["direction"] = np.where(hist["move"] >= 0, "up", "down")
            bars = alt.Chart(hist).mark_bar(cornerRadiusEnd=4).encode(
                x=alt.X("label:N", title="Earnings date", sort=None),
                y=alt.Y("abs_move:Q", title="Absolute move (close to close)", axis=alt.Axis(format="%")),
                color=alt.Color("direction:N", scale=alt.Scale(domain=["up", "down"], range=[BLUE, ORANGE]),
                                legend=alt.Legend(orient="top", title="Direction")),
                tooltip=[alt.Tooltip("label:N", title="date"), alt.Tooltip("timing:N"),
                         alt.Tooltip("pre_close:Q", format="$,.2f"), alt.Tooltip("post_close:Q", format="$,.2f"),
                         alt.Tooltip("move:Q", format="+.1%")])
            rule = alt.Chart(pd.DataFrame({"y": [cmp_move]})).mark_rule(color="#191919", strokeDash=[5, 3],
                                                                         strokeWidth=2).encode(y="y:Q")
            lbl = alt.Chart(pd.DataFrame({"y": [cmp_move], "t": [f"{cmp_label} ±{cmp_move:.1%}"]})).mark_text(
                align="left", dx=4, dy=-7, color="#191919").encode(y="y:Q", text="t:N", x=alt.value(0))
            st.altair_chart((bars + rule + lbl).properties(height=340), width="stretch")
            if "implied_move" in hist.columns:
                st.markdown("**Implied vs. realized, event by event** (your file had pre-earnings implied moves):")
                beat = (hist["abs_minus_implied"] > 0).mean()
                st.caption(f"The realized move beat the implied move in {beat:.0%} of these events. "
                           "abs_minus_implied ≈ a long straddle's profit as % of the stock price at an expiry "
                           "right after earnings (ignores time value left and trading costs).")
            show = hist.drop(columns=["label", "direction"])
            st.dataframe(show, hide_index=True, column_config={
                c_: st.column_config.NumberColumn(format="percent") for c_ in
                ["move", "abs_move", "implied_move", "abs_minus_implied"] if c_ in show.columns})
            st.caption("Past moves are history, not a forecast, and the comparison uses today's estimate "
                       "for every past date unless your file supplies the implied move at each date. "
                       "Timing labels inferred from Yahoo's announcement time should be checked.")

# ============================================================== method ======================
with tabs[5]:
    st.subheader("Method, assumptions and checks")
    st.markdown(r"""
**Implied move.** $m = (C_{ATM} + P_{ATM})/S$, using the at-the-money call and put in the first
expiration after earnings, priced at the mid of bid and ask. Break-evens at expiration: $K_P - D$ and
$K_C + D$, where $D$ = call + put paid per share.

**Implied volatility and repricing.** Each option's IV is backed out of its price with
Black-Scholes-Merton (bisection). A scenario moves the stock to $S(1+\text{move})$, shifts every
IV by the same number of vol points, removes the days that passed, and reprices. P&L = new value − cost.
At expiration the value is the payoff.

**IV-crush estimate (model, term structure).** Two expirations after earnings both contain the
same one-day earnings jump: $\sigma_1^2 T_1 = \sigma_{base}^2 T_1 + s_E^2$ and
$\sigma_2^2 T_2 = \sigma_{base}^2 T_2 + s_E^2$. Subtracting gives the normal volatility
$\sigma_{base}^2 = (\sigma_2^2 T_2 - \sigma_1^2 T_1)/(T_2 - T_1)$ and the jump $s_E^2 = (\sigma_1^2 - \sigma_{base}^2)T_1$.
After the announcement, IV should fall toward $\sigma_{base}$; the expected absolute jump is $s_E\sqrt{2/\pi}$
(normal move). Assumes normal volatility is the same in both periods.

**Greek attribution.** $\Delta P\&L \approx \Delta\,dS + \tfrac12\Gamma\,dS^2 + \text{vega}\,d\sigma + \theta\,dt$,
compared with full repricing (the difference is shown).

**Realized moves.** BMO: previous close → close on the earnings date. AMC: close on the earnings date →
next close.

**Assumptions** (labelled on screen): European exercise; one IV change for every option; constant
r and q; contract multiplier 100; calendar days / 365; mid prices (real trades cost the spread).

**Checks** (`pytest`, see README → Tests): Hull's Ch. 15 Black-Scholes example; put-call parity;
Monte Carlo price; greeks vs. finite differences; hand calculations of break-evens, payoffs and the
implied move on the AVGO 310 straddle from the Yahoo snapshot; repricing at expiry equals the payoff; long + short = 0;
break-evens at expiry match the closed form; IV round trips; hand-built price series for BMO/AMC windows.
""")
