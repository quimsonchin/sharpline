"""
Streamlit Dashboard for MoJ vs Pinnacle Tennis Odds Comparison
Shows betting opportunities with positive Expected Value (EV)
"""
# TODO: Implement tennis dashboard
# Copy structure from dashboard_soccer.py and modify:
# - Update title to "Tennis Odds Comparison Dashboard"
# - Update data paths to load from ../output/tennis/
# - Remove draw odds (tennis is 2-way: Player A vs Player B)

import streamlit as st

st.title("MoJ vs Pinnacle | Tennis Odds Comparison Dashboard")
st.info("This dashboard needs to be implemented. Copy from dashboard_soccer.py and adjust paths.")
st.markdown("""
**Implementation Steps:**
1. Copy all code from dashboard_soccer.py
2. Update title and headers to "Tennis"
3. Change data paths to load from `../output/tennis/`
4. Remove all draw odds functionality (tennis is 2-way markets only)
5. Adjust column headers (Player A vs Player B instead of Home/Away)
6. Update EV filters to handle 2-way markets
""")

