"""
Streamlit Dashboard for MoJ vs Pinnacle Tennis Odds Comparison
Shows tennis betting opportunities with positive Expected Value (EV)
"""
import streamlit as st
import pandas as pd
from pathlib import Path

# Page config
st.set_page_config(
    page_title="Tennis Odds Comparison | MoJ vs Pinnacle",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for professional styling
st.markdown("""
    <style>
    .main > div {
        padding-top: 1rem;
    }
    h1 {
        color: #1f2937;
        font-weight: 600;
        border-bottom: 2px solid #3b82f6;
        padding-bottom: 0.5rem;
        margin-bottom: 1rem;
    }
    h2 {
        color: #374151;
        font-weight: 500;
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }
    .stMetric {
        background-color: #1f2937;
        padding: 1rem;
        border-radius: 0.5rem;
        border: 1px solid #374151;
        color: white;
    }
    .stMetric > div > div {
        color: white !important;
    }
    .stMetric [data-testid="metric-value"] {
        color: white !important;
    }
    .stMetric [data-testid="metric-label"] {
        color: #d1d5db !important;
    }
    /* Fix text readability in colored cells */
    .stDataFrame td {
        color: #1f2937 !important;
        font-weight: 500;
    }
    /* Dark green background with white text */
    .stDataFrame td[style*="background-color: rgb(0, 100, 0)"] {
        background-color: #065f46 !important;
        color: white !important;
    }
    /* Light yellow background with dark text */
    .stDataFrame td[style*="background-color: rgb(255, 255, 224)"] {
        background-color: #fef3c7 !important;
        color: #92400e !important;
    }
    /* Light green background with dark text */
    .stDataFrame td[style*="background-color: rgb(240, 255, 240)"] {
        background-color: #d1fae5 !important;
        color: #065f46 !important;
    }
    /* Pink background with dark text */
    .stDataFrame td[style*="background-color: rgb(255, 192, 203)"] {
        background-color: #fce7f3 !important;
        color: #831843 !important;
    }
    </style>
""", unsafe_allow_html=True)

# Load data
@st.cache_data
def load_data():
    script_dir = Path(__file__).parent.resolve()
    # Go up one directory from dashboards/ to odds_pipeline/
    pipeline_dir = script_dir.parent
    full_path = pipeline_dir / "sports_data" / "tennis" / "comparison_tennis_moneyline.csv"
    filtered_path = pipeline_dir / "sports_data" / "tennis" / "comparison_tennis_moneyline_filtered.csv"
    
    try:
        df_all = pd.read_csv(full_path)
        df_filtered = pd.read_csv(filtered_path)
        return df_all, df_filtered
    except FileNotFoundError:
        return None, None

df_all, df_filtered = load_data()

# Header
col_title, col_refresh = st.columns([4, 1])
with col_title:
    st.title("Tennis Odds | MoJ vs Pinnacle")
    st.markdown("**Identify positive Expected Value (EV) tennis betting opportunities**")
with col_refresh:
    st.markdown("") # Spacer
    if st.button("Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

st.markdown("---")

# Color Legend at top
with st.expander("Color Legend & Guide", expanded=False):
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Expected Value (EV) Color Coding:**")
        st.markdown("""
        - **Dark Green**: EV > 5% (Excellent opportunity)
        - **Light Yellow**: EV > 2% (Very good opportunity)
        - **Pale Green**: EV > 0% (Positive EV)
        - **Pink**: EV < -2% (Negative EV - avoid)
        - **White**: -2% ≤ EV ≤ 0% (Neutral)
        """)
    
    with col2:
        st.markdown("**MoJ Favored Delta Color Coding:**")
        st.markdown("""
        - **Dark Green**: Delta > 0.8 (Huge advantage)
        - **Light Yellow**: Delta > 0.5 (Big advantage)
        - **Pale Green**: Delta > 0.3 (Good advantage)
        """)
        st.markdown("**Note:** Delta = MoJ Odds - Pinnacle Odds")
        st.markdown("**Tennis Note:** 2-way markets only (no draw)")

st.markdown("---")

if df_all is None:
    st.error("ERROR: No comparison data found. Run `python compare_driver_tennis.py` first!")
    st.stop()

# Define helper functions
def get_moj_favored_bets(row, delta_threshold, max_moj_odds, max_pin_odds, min_quality):
    """Find MoJ favored betting opportunities for a tennis match"""
    if row['match_quality'] < min_quality:
        return None
    
    bets = []
    
    # Check player 1
    if (pd.notna(row['moj_player1_odds']) and pd.notna(row['pin_player1_odds']) and 
        row['moj_player1_odds'] <= max_moj_odds and row['pin_player1_odds'] <= max_pin_odds and
        row['moj_player1_odds'] - row['pin_player1_odds'] >= delta_threshold):
        delta = row['moj_player1_odds'] - row['pin_player1_odds']
        bets.append(('PLAYER_1', row['player_1'], row['moj_player1_odds'], row['pin_player1_odds'], delta))
    
    # Check player 2
    if (pd.notna(row['moj_player2_odds']) and pd.notna(row['pin_player2_odds']) and 
        row['moj_player2_odds'] <= max_moj_odds and row['pin_player2_odds'] <= max_pin_odds and
        row['moj_player2_odds'] - row['pin_player2_odds'] >= delta_threshold):
        delta = row['moj_player2_odds'] - row['pin_player2_odds']
        bets.append(('PLAYER_2', row['player_2'], row['moj_player2_odds'], row['pin_player2_odds'], delta))
    
    if not bets:
        return None
    # Return bet with highest delta (biggest advantage)
    return max(bets, key=lambda x: x[4])

# Sidebar filters
st.sidebar.header("Filter Settings")
st.sidebar.markdown("Adjust criteria to refine results")

# Global Max Odds Filters
st.sidebar.subheader("Max Odds Filters (All Sections)")
max_moj_odds_global = st.sidebar.slider("Max MoJ Odds", 1.0, 20.0, 10.0, 0.5, key="max_moj_global")
max_pin_odds_global = st.sidebar.slider("Max Pinnacle Odds", 1.0, 20.0, 10.0, 0.5, key="max_pin_global")

st.sidebar.markdown("---")

# MoJ Favored Section
st.sidebar.subheader("MoJ Favored Matches")
moj_delta_threshold = st.sidebar.slider("Minimum Odds Difference", 0.0, 3.5, 0.30, 0.05)
moj_min_quality = st.sidebar.slider("Min Match Quality (MoJ Favored)", 0, 100, 85, 5)

st.sidebar.markdown("---")

# EV Section
st.sidebar.subheader("Expected Value (EV) Filters")
min_ev = st.sidebar.slider("Minimum EV %", -10.0, 20.0, 0.0, 0.5)
min_match_quality = st.sidebar.slider("Min Match Quality (EV)", 0, 100, 80, 5)

st.sidebar.markdown("---")

# Complete Comparison Table Filters
st.sidebar.subheader("Complete Comparison EV Filter")
st.sidebar.markdown("**Show matches with EV in:**")

# Create individual checkboxes for each category
ev_excellent = st.sidebar.checkbox("Excellent (>5%)", value=True, key="ev_excellent")
ev_very_good = st.sidebar.checkbox("Very Good (2-5%)", value=True, key="ev_very_good")
ev_positive = st.sidebar.checkbox("Positive (0-2%)", value=True, key="ev_positive")
ev_neutral = st.sidebar.checkbox("Neutral (-2% to 0%)", value=True, key="ev_neutral")
ev_negative = st.sidebar.checkbox("Negative (<-2%)", value=True, key="ev_negative")

# Build the list of selected categories
ev_categories = []
if ev_excellent:
    ev_categories.append("Excellent (>5%)")
if ev_very_good:
    ev_categories.append("Very Good (2-5%)")
if ev_positive:
    ev_categories.append("Positive (0-2%)")
if ev_neutral:
    ev_categories.append("Neutral (-2% to 0%)")
if ev_negative:
    ev_categories.append("Negative (<-2%)")

st.sidebar.markdown("---")

# View Selection
st.sidebar.subheader("View Selection")
view_mode = st.sidebar.radio(
    "Select View",
    ["Top Opportunities (EV)", "MoJ Favored Matches", "Complete Comparison", "All Views"],
    index=3
)

# Summary metrics
st.header("Summary Statistics")
col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Total Matches", len(df_all))
with col2:
    positive_ev_count = len(df_filtered) if df_filtered is not None and not df_filtered.empty else 0
    st.metric("Positive EV Bets", positive_ev_count)
with col3:
    # Count MoJ favored matches with current settings
    moj_favored_count = 0
    for idx, row in df_all.iterrows():
        bet = get_moj_favored_bets(row, moj_delta_threshold, max_moj_odds_global, max_pin_odds_global, moj_min_quality)
        if bet:
            moj_favored_count += 1
    st.metric("MoJ Favored Bets", moj_favored_count)
with col4:
    if not df_all.empty:
        avg_ev_p1 = df_all['ev_player1_per_100'].mean()
        avg_ev_p2 = df_all['ev_player2_per_100'].mean()
        avg_ev = (avg_ev_p1 + avg_ev_p2) / 2
        st.metric("Average EV", f"{avg_ev:.2f}%")
    else:
        st.metric("Average EV", "N/A")
with col5:
    if not df_all.empty:
        avg_quality = df_all['match_quality'].mean()
        st.metric("Avg Match Quality", f"{avg_quality:.0f}%")
    else:
        st.metric("Avg Match Quality", "N/A")

st.markdown("---")

# ============================================================================
# TOP BETTING OPPORTUNITIES (EV BASED) - SHOWN FIRST
# ============================================================================
if view_mode in ["Top Opportunities (EV)", "All Views"]:
    st.header("Top Betting Opportunities (Expected Value)")
    st.markdown("**Filter Criteria:** Based on EV filters + global max odds | Positive EV opportunities")

    if df_filtered is not None and not df_filtered.empty:
        # Apply additional filters from sidebar
        filtered_display = df_filtered[
            (df_filtered['match_quality'] >= min_match_quality)
        ].copy()
        
        # Find best EV for each match (player 1 or player 2)
        def get_best_bet(row):
            bets = []
            # Check MoJ and Pin odds against respective max odds
            if (pd.notna(row['ev_player1_per_100']) and row['ev_player1_per_100'] >= min_ev and 
                row['moj_player1_odds'] <= max_moj_odds_global and 
                pd.notna(row.get('pin_player1_odds')) and row['pin_player1_odds'] <= max_pin_odds_global):
                bets.append(('PLAYER 1', row['player_1'], row['moj_player1_odds'], row['ev_player1_per_100']))
            if (pd.notna(row['ev_player2_per_100']) and row['ev_player2_per_100'] >= min_ev and 
                row['moj_player2_odds'] <= max_moj_odds_global and
                pd.notna(row.get('pin_player2_odds')) and row['pin_player2_odds'] <= max_pin_odds_global):
                bets.append(('PLAYER 2', row['player_2'], row['moj_player2_odds'], row['ev_player2_per_100']))
            
            if not bets:
                return None
            # Return bet with highest EV
            return max(bets, key=lambda x: x[3])
        
        best_bets = []
        for idx, row in filtered_display.iterrows():
            bet = get_best_bet(row)
            if bet:
                bet_type, player, odds, ev = bet
                # Format datetime for display
                match_datetime = row.get('match_datetime_utc', '')
                if pd.notna(match_datetime) and match_datetime != '':
                    try:
                        dt = pd.to_datetime(match_datetime)
                        formatted_datetime = dt.strftime("%m/%d %H:%M")
                    except:
                        formatted_datetime = str(match_datetime)[:16] if len(str(match_datetime)) > 16 else str(match_datetime)
                else:
                    formatted_datetime = "TBD"
                
                best_bets.append({
                    'Date & Time': formatted_datetime,
                    'Tournament': row['tournament'],
                    'Match': f"{row['player_1']} vs {row['player_2']}",
                    'Best Bet': f"{bet_type}: {player}",
                    'MoJ Player 1': f"{row['moj_player1_odds']:.2f}" if pd.notna(row['moj_player1_odds']) else "N/A",
                    'MoJ Player 2': f"{row['moj_player2_odds']:.2f}" if pd.notna(row['moj_player2_odds']) else "N/A",
                    'Best EV %': f"{ev:.2f}%",
                    'Match Quality': f"{row['match_quality']:.0f}%"
                })
        
        if best_bets:
            df_best = pd.DataFrame(best_bets)
            
            # Color code by EV with readable colors
            def highlight_ev(val):
                styles = [''] * len(val)
                if 'Best EV %' in val.name:
                    for i, cell_val in enumerate(val):
                        if cell_val != "N/A":
                            try:
                                ev_val = float(cell_val.replace('%', ''))
                                if ev_val > 5:
                                    styles[i] = "background-color: #065f46; color: white; font-weight: bold"
                                elif ev_val > 2:
                                    styles[i] = "background-color: #fef3c7; color: #92400e; font-weight: bold"
                                elif ev_val > 0:
                                    styles[i] = "background-color: #d1fae5; color: #065f46; font-weight: bold"
                            except:
                                pass
                return styles
            
            st.dataframe(
                df_best.style.apply(highlight_ev, axis=0),
                use_container_width=True,
                hide_index=True
            )
            st.markdown(f"**{len(best_bets)} betting opportunities found**")
        else:
            st.info("No opportunities match your current filter criteria. Adjust filters in the sidebar.")
    else:
        st.info("No positive EV opportunities found in the dataset.")
    
    if view_mode == "All Views":
        st.markdown("---")

# ============================================================================
# MOJ FAVORED MATCHES - SHOWN SECOND
# ============================================================================
if view_mode in ["MoJ Favored Matches", "All Views"]:
    st.header("MoJ Favored Matches (Odds Delta)")
    st.markdown(f"**Filter Criteria:** MoJ odds ≤ {max_moj_odds_global}, Pin odds ≤ {max_pin_odds_global}, Delta ≥ {moj_delta_threshold}, Quality ≥ {moj_min_quality}%")
    
    moj_favored = []
    for idx, row in df_all.iterrows():
        bet = get_moj_favored_bets(row, moj_delta_threshold, max_moj_odds_global, max_pin_odds_global, moj_min_quality)
        if bet:
            bet_type, player, moj_odds, pin_odds, delta = bet
            
            # Format datetime for display
            match_datetime = row.get('match_datetime_utc', '')
            if pd.notna(match_datetime) and match_datetime != '':
                try:
                    dt = pd.to_datetime(match_datetime)
                    formatted_datetime = dt.strftime("%m/%d %H:%M")
                except:
                    formatted_datetime = str(match_datetime)[:16] if len(str(match_datetime)) > 16 else str(match_datetime)
            else:
                formatted_datetime = "TBD"
            
            # Get EV for the selected bet
            if bet_type == 'PLAYER_1':
                ev_val = row.get('ev_player1_per_100', 0)
            else:
                ev_val = row.get('ev_player2_per_100', 0)
            
            moj_favored.append({
                'Date & Time': formatted_datetime,
                'Tournament': row['tournament'],
                'Match': f"{row['player_1']} vs {row['player_2']}",
                'Bet On': f"{bet_type.replace('_', ' ')}: {player}",
                'MoJ Odds': f"{moj_odds:.2f}",
                'Pin Odds': f"{pin_odds:.2f}",
                'Delta (Δ)': f"{delta:.2f}",
                'EV %': f"{ev_val:.2f}%" if pd.notna(ev_val) else "N/A",
                'Match Quality': f"{row['match_quality']:.0f}%"
            })
    
    if moj_favored:
        df_moj = pd.DataFrame(moj_favored)
        
        # Color code Delta column
        def highlight_delta(val):
            styles = [''] * len(val)
            if 'Delta (Δ)' in val.name:
                for i, cell_val in enumerate(val):
                    if cell_val != "N/A":
                        try:
                            delta_val = float(cell_val)
                            if delta_val > 0.8:
                                styles[i] = "background-color: #065f46; color: white; font-weight: bold"
                            elif delta_val > 0.5:
                                styles[i] = "background-color: #fef3c7; color: #92400e; font-weight: bold"
                            elif delta_val > 0.3:
                                styles[i] = "background-color: #d1fae5; color: #065f46; font-weight: bold"
                        except:
                            pass
            return styles
        
        st.dataframe(
            df_moj.style.apply(highlight_delta, axis=0),
            use_container_width=True,
            hide_index=True
        )
        st.markdown(f"**{len(moj_favored)} MoJ favored bets found** (MoJ offers better odds than Pinnacle)")
    else:
        st.info("No MoJ favored matches found with current filter criteria. Adjust filters in the sidebar.")
    
    if view_mode == "All Views":
        st.markdown("---")

# ============================================================================
# COMPLETE COMPARISON TABLE - SHOWN THIRD
# ============================================================================
if view_mode in ["Complete Comparison", "All Views"]:
    st.header("Complete Odds Comparison Table")
    st.markdown("**All matched tennis matches with detailed comparison**")
    
    if not df_all.empty:
        # Classify each row by EV category
        def classify_ev(row):
            # Get max EV from both players
            ev1 = row.get('ev_player1_per_100', -999)
            ev2 = row.get('ev_player2_per_100', -999)
            max_ev = max(ev1, ev2) if pd.notna(ev1) and pd.notna(ev2) else -999
            
            if max_ev > 5:
                return "Excellent (>5%)"
            elif max_ev > 2:
                return "Very Good (2-5%)"
            elif max_ev > 0:
                return "Positive (0-2%)"
            elif max_ev >= -2:
                return "Neutral (-2% to 0%)"
            else:
                return "Negative (<-2%)"
        
        df_all['EV_Category'] = df_all.apply(classify_ev, axis=1)
        
        # Filter by selected EV categories
        if ev_categories:
            df_display = df_all[df_all['EV_Category'].isin(ev_categories)].copy()
        else:
            df_display = pd.DataFrame()  # Empty if no categories selected
        
        if not df_display.empty:
            # Format for display
            display_cols = []
            for idx, row in df_display.iterrows():
                # Format datetime
                match_datetime = row.get('match_datetime_utc', '')
                if pd.notna(match_datetime) and match_datetime != '':
                    try:
                        dt = pd.to_datetime(match_datetime)
                        formatted_datetime = dt.strftime("%m/%d %H:%M")
                    except:
                        formatted_datetime = str(match_datetime)[:16] if len(str(match_datetime)) > 16 else str(match_datetime)
                else:
                    formatted_datetime = "TBD"
                
                display_cols.append({
                    'Date & Time': formatted_datetime,
                    'Tournament': row['tournament'],
                    'Player 1': row['player_1'],
                    'Player 2': row['player_2'],
                    'MoJ P1': f"{row['moj_player1_odds']:.2f}" if pd.notna(row['moj_player1_odds']) else "N/A",
                    'MoJ P2': f"{row['moj_player2_odds']:.2f}" if pd.notna(row['moj_player2_odds']) else "N/A",
                    'Pin P1': f"{row['pin_player1_odds']:.2f}" if pd.notna(row['pin_player1_odds']) else "N/A",
                    'Pin P2': f"{row['pin_player2_odds']:.2f}" if pd.notna(row['pin_player2_odds']) else "N/A",
                    'EV P1 %': f"{row['ev_player1_per_100']:.2f}" if pd.notna(row['ev_player1_per_100']) else "N/A",
                    'EV P2 %': f"{row['ev_player2_per_100']:.2f}" if pd.notna(row['ev_player2_per_100']) else "N/A",
                    'Δ P1': f"{row['delta_player1']:.2f}" if pd.notna(row['delta_player1']) else "N/A",
                    'Δ P2': f"{row['delta_player2']:.2f}" if pd.notna(row['delta_player2']) else "N/A",
                    'Quality': f"{row['match_quality']:.0f}%"
                })
            
            df_show = pd.DataFrame(display_cols)
            
            # Color code EV columns
            def highlight_ev_complete(val):
                styles = [''] * len(val)
                if 'EV P1 %' in val.name or 'EV P2 %' in val.name:
                    for i, cell_val in enumerate(val):
                        if cell_val != "N/A":
                            try:
                                ev_val = float(cell_val)
                                if ev_val > 5:
                                    styles[i] = "background-color: #065f46; color: white; font-weight: bold"
                                elif ev_val > 2:
                                    styles[i] = "background-color: #fef3c7; color: #92400e; font-weight: bold"
                                elif ev_val > 0:
                                    styles[i] = "background-color: #d1fae5; color: #065f46; font-weight: bold"
                                elif ev_val < -2:
                                    styles[i] = "background-color: #fce7f3; color: #831843; font-weight: bold"
                            except:
                                pass
                return styles
            
            st.dataframe(
                df_show.style.apply(highlight_ev_complete, axis=0),
                use_container_width=True,
                hide_index=True,
                height=600
            )
            st.markdown(f"**{len(df_show)} matches displayed** (filtered by selected EV categories)")
        else:
            st.info("No matches found with selected EV categories. Adjust filters in the sidebar.")
    else:
        st.info("No comparison data available.")

# Footer
st.markdown("---")
st.markdown("""
**How to Use This Dashboard:**
1. **Top Opportunities**: Best bets ranked by Expected Value
2. **MoJ Favored**: Matches where MoJ offers significantly better odds than Pinnacle
3. **Complete Comparison**: Full dataset with all odds and calculations

**Tips:**
- Focus on matches with EV > 2% for best opportunities
- Higher match quality (>90%) means better name matching between sources
- Delta shows how much better MoJ odds are vs Pinnacle
- Tennis is 2-way betting only (no draw option)
""")
