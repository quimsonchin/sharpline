"""sharpline dashboard - run with: python run.py --dashboard"""
import importlib
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# streamlit runs this file on its own, so make the sharpline package importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
# the SSD is exFAT which doesnt always update folder timestamps, so python can miss new files without this
importlib.invalidate_caches()

import pandas as pd
import streamlit as st

from sharpline.dashboard import data
from sharpline.paths import ROOT

st.set_page_config(page_title="sharpline", layout="wide")

# tighter spacing so more fits on screen
st.markdown("""
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 1rem;}
h1 {font-size: 1.8rem !important; margin-bottom: 0 !important;}
[data-testid="stMetric"] {background: rgba(128,128,128,0.08); border-radius: 8px; padding: 0.6rem 0.9rem;}
[data-testid="stMetricValue"] {font-size: 1.5rem;}
section[data-testid="stSidebar"] .block-container {padding-top: 1rem;}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def get_bets(sports):
    return data.load_bets(list(sports))


@st.cache_data
def get_spreads():
    return data.load_spreads()


def ev_color(v):
    # green when the bet is worth it, red when its clearly not
    if pd.isna(v):
        return ""
    if v >= 2:
        return "color: #16a34a; font-weight: 600"
    if v > 0:
        return "color: #22c55e"
    if v <= -5:
        return "color: #ef4444"
    return "color: gray"


def show_table(df, height=None):
    cols = {
        "Time": st.column_config.DatetimeColumn(format="MMM D, HH:mm"),
        "Book odds": st.column_config.NumberColumn(format="%.2f"),
        "Sharp odds": st.column_config.NumberColumn(format="%.2f"),
        "Fair %": st.column_config.NumberColumn(format="%.1f%%"),
        "EV %": st.column_config.NumberColumn(format="%+.2f%%"),
        "Quality": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
    }
    styled = df.style.map(ev_color, subset=["EV %"])
    kwargs = {"height": height} if height else {}
    st.dataframe(styled, column_config=cols, hide_index=True, width="stretch", **kwargs)


# sidebar: just the stuff you actually change
with st.sidebar:
    st.markdown("### sharpline")
    sport = st.selectbox("Sport", ["All sports"] + [s.title() for s in data.SPORTS])
    min_ev = st.slider("Min EV %", -5.0, 10.0, 0.0, 0.5)
    max_odds = st.slider("Max odds", 1.5, 20.0, 10.0, 0.5, help="Long shots are noisy, cap them here")
    with st.expander("More filters"):
        min_quality = st.slider("Min match quality", 50, 100, 80, 5,
                                help="How sure the matcher is that both books are the same game")
        search = st.text_input("Search team or league")

    st.divider()
    sports = tuple(data.SPORTS) if sport == "All sports" else (sport.lower(),)
    if st.button("Run pipeline", width="stretch", help="Scrapes + compares the selected sport (uses API credits)"):
        with st.spinner("Running pipeline, this can take a few minutes..."):
            done = subprocess.run([sys.executable, str(ROOT / "run.py"), "--sports", ",".join(sports)], cwd=ROOT)
        st.cache_data.clear()
        st.toast("Pipeline finished" if done.returncode == 0 else "Pipeline had errors, check the terminal")
    if st.button("Reload data", width="stretch"):
        st.cache_data.clear()

bets = get_bets(sports)
updated = data.last_updated(sports)

# header
st.title("sharpline")
st.caption("Bets where the sportsbook pays more than the sharp market's fair price"
           + (f" · last run {updated:%b %d, %H:%M}" if updated else ""))

if bets.empty:
    st.info("No data yet. Hit **Run pipeline** in the sidebar, or run `python run.py` in a terminal.")
    st.stop()

# apply filters
view = bets[(bets["Book odds"] <= max_odds) & (bets["Quality"] >= min_quality)]
if search:
    s = search.lower()
    view = view[view["Match"].str.lower().str.contains(s) | view["League"].astype(str).str.lower().str.contains(s)]
value = view[view["EV %"] >= min_ev].sort_values("EV %", ascending=False)

# the 4 numbers that matter
c1, c2, c3, c4 = st.columns(4)
c1.metric("+EV bets", len(value))
c2.metric("Best edge", f"{value['EV %'].max():+.1f}%" if len(value) else "–")
c3.metric("Avg edge", f"{value['EV %'].mean():+.1f}%" if len(value) else "–")
c4.metric("Bets compared", f"{len(view):,}")

# pick one view at a time instead of stacking every table on one long page
# (only the chosen table gets drawn, st.tabs squashes tables that start hidden)
show_cols = ["Time", "League", "Match", "Pick", "Book odds", "Sharp odds", "Fair %", "EV %", "Quality"]
if sport == "All sports":
    show_cols.insert(1, "Sport")

views = ["Value bets", "All bets"]
if "basketball" in sports:
    views.append("Spreads")
pick = st.segmented_control("View", views, default="Value bets", label_visibility="collapsed") or "Value bets"

if pick == "Value bets":
    if value.empty:
        st.info(f"No bets with EV ≥ {min_ev:+.1f}% right now. Try lowering Min EV % in the sidebar.")
    else:
        show_table(value[show_cols])

elif pick == "All bets":
    show_table(view.sort_values("EV %", ascending=False)[show_cols], height=520)

else:
    spreads = get_spreads()
    if spreads.empty:
        st.info("No spread data yet. Run the pipeline for basketball.")
    else:
        styled = spreads.style.map(ev_color, subset=["EV home %", "EV away %"]).format(
            {"Book line": "{:+.1f}", "Sharp line": "{:+.1f}", "Book home": "{:.2f}", "Book away": "{:.2f}",
             "EV home %": "{:+.2f}%", "EV away %": "{:+.2f}%"})
        st.dataframe(styled, hide_index=True, width="stretch")

st.caption("EV % = expected profit per $100 bet, using the sharp book's no-vig odds as the true probability.")
