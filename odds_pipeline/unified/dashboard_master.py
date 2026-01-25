"""
Master Dashboard - All Sports in One View
Shows betting opportunities across Soccer, Basketball, Hockey, Tennis, and Football
Navigate between sports using the sidebar dropdown
"""
import streamlit as st
import pandas as pd
from pathlib import Path
import subprocess
import sys
import time
import threading
from datetime import datetime, timedelta

# Page config
st.set_page_config(
    page_title="MoJ vs Pinnacle | Master Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Auto-refresh functionality
@st.cache_data(ttl=300)  # Cache for 5 minutes
def run_pipeline_background():
    """Run the pipeline in the background"""
    try:
        script_dir = Path(__file__).parent
        pipeline_script = script_dir / "run_all_pipeline.py"
        
        # Run pipeline silently
        result = subprocess.run(
            [sys.executable, str(pipeline_script)],
            cwd=script_dir,
            capture_output=True,
            text=True,
            timeout=600  # 10 minute timeout
        )
        
        if result.returncode == 0:
            st.success("Pipeline completed successfully!")
            return True
        else:
            st.error(f"Pipeline failed: {result.stderr}")
            return False
    except Exception as e:
        st.error(f"Pipeline error: {e}")
        return False

def get_last_pipeline_time():
    """Get the last time pipeline was run"""
    if 'last_pipeline_time' not in st.session_state:
        st.session_state.last_pipeline_time = datetime.now()
    return st.session_state.last_pipeline_time

def should_run_pipeline():
    """Check if pipeline should run based on 5-minute interval"""
    last_time = get_last_pipeline_time()
    now = datetime.now()
    
    # Run if 5 minutes have passed
    if (now - last_time).total_seconds() >= 300:  # 300 seconds = 5 minutes
        return True
    return False

def run_pipeline_if_needed():
    """Run pipeline if 5 minutes have passed"""
    if should_run_pipeline():
        st.info("Running pipeline automatically...")
        
        # Run pipeline in background thread to avoid blocking
        def run_pipeline():
            try:
                script_dir = Path(__file__).parent
                pipeline_script = script_dir / "run_all_pipeline.py"
                
                result = subprocess.run(
                    [sys.executable, str(pipeline_script)],
                    cwd=script_dir,
                    capture_output=True,
                    text=True,
                    timeout=600  # 10 minute timeout
                )
                
                if result.returncode == 0:
                    st.session_state.pipeline_status = "completed"
                    st.session_state.last_pipeline_time = datetime.now()
                    st.rerun()  # Refresh the page
                else:
                    st.session_state.pipeline_status = "failed"
                    
            except Exception as e:
                st.session_state.pipeline_status = f"error: {e}"
        
        # Start pipeline in background
        thread = threading.Thread(target=run_pipeline, daemon=True)
        thread.start()
        
        # Update status
        st.session_state.pipeline_status = "running"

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
        font-weight: 500;
    }
    </style>
""", unsafe_allow_html=True)

# Load all sports data
@st.cache_data
def load_all_sports_data():
    """Load data for all sports"""
    script_dir = Path(__file__).parent.resolve()
    pipeline_dir = script_dir.parent
    sports_data_dir = pipeline_dir / "sports_data"
    
    data = {}
    
    # Soccer
    try:
        soccer_path = sports_data_dir / "soccer" / "comparison_soccer_moneyline.csv"
        data['soccer'] = pd.read_csv(soccer_path) if soccer_path.exists() else pd.DataFrame()
    except:
        data['soccer'] = pd.DataFrame()
    
    # Basketball
    try:
        basketball_path = sports_data_dir / "basketball" / "comparison_basketball_moneyline.csv"
        data['basketball'] = pd.read_csv(basketball_path) if basketball_path.exists() else pd.DataFrame()
    except:
        data['basketball'] = pd.DataFrame()
    
    # Hockey
    try:
        hockey_path = sports_data_dir / "hockey" / "comparison_hockey_moneyline.csv"
        data['hockey'] = pd.read_csv(hockey_path) if hockey_path.exists() else pd.DataFrame()
    except:
        data['hockey'] = pd.DataFrame()
    
    # Tennis
    try:
        tennis_path = sports_data_dir / "tennis" / "comparison_tennis_moneyline.csv"
        data['tennis'] = pd.read_csv(tennis_path) if tennis_path.exists() else pd.DataFrame()
    except:
        data['tennis'] = pd.DataFrame()
    
    # Football
    try:
        football_path = sports_data_dir / "football" / "comparison_football_moneyline.csv"
        data['football'] = pd.read_csv(football_path) if football_path.exists() else pd.DataFrame()
    except:
        data['football'] = pd.DataFrame()
    
    return data

@st.cache_data
def load_basketball_spreads_data():
    """Load basketball spreads data"""
    script_dir = Path(__file__).parent.resolve()
    pipeline_dir = script_dir.parent
    full_path = pipeline_dir / "sports_data" / "basketball" / "comparison_basketball_spreads.csv"
    filtered_path = pipeline_dir / "sports_data" / "basketball" / "comparison_basketball_spreads_filtered.csv"
    
    try:
        df_all = pd.read_csv(full_path)
        df_filtered = pd.read_csv(filtered_path)
        return df_all, df_filtered
    except FileNotFoundError:
        return None, None

# Header
col_title, col_refresh = st.columns([4, 1])
with col_title:
    st.title("MoJ vs Pinnacle | Master Dashboard")
    st.markdown("**All Sports - Identify positive Expected Value (EV) betting opportunities**")
with col_refresh:
    st.markdown("") # Spacer
    if st.button("Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# Auto-refresh status and control
st.markdown("---")

# Check if pipeline should run automatically
run_pipeline_if_needed()

# Display auto-refresh status
col_status, col_control, col_info = st.columns([2, 1, 1])

with col_status:
    last_time = get_last_pipeline_time()
    time_since = datetime.now() - last_time
    minutes_since = int(time_since.total_seconds() / 60)
    
    if minutes_since < 5:
        remaining = 5 - minutes_since
        st.info(f"Auto-refresh in {remaining} minutes")
    else:
        st.success("Ready for auto-refresh")

with col_control:
    if st.button("Run Pipeline Now", use_container_width=True):
        st.session_state.last_pipeline_time = datetime.now() - timedelta(minutes=6)  # Force run
        st.rerun()

with col_info:
    if 'pipeline_status' in st.session_state:
        if st.session_state.pipeline_status == "running":
            st.warning("Pipeline running...")
        elif st.session_state.pipeline_status == "completed":
            st.success("Pipeline completed!")
        elif st.session_state.pipeline_status == "failed":
            st.error("Pipeline failed")
        elif st.session_state.pipeline_status.startswith("error"):
            st.error("Pipeline error")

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

st.markdown("---")

# Load all data
all_data = load_all_sports_data()

# Check if any data is available
total_matches = sum(len(df) for df in all_data.values() if not df.empty)
if total_matches == 0:
    st.error("ERROR: No comparison data found. Run the pipeline first!")
    st.stop()

# Sidebar - Sport Selection
st.sidebar.header("Sport Selection")
sport_choice = st.sidebar.selectbox(
    "Choose Sport",
    ["Soccer", "Basketball", "Hockey", "Tennis", "Football"],
    index=0
)

# Auto-refresh control
st.sidebar.header("Auto-Refresh")
auto_refresh = st.sidebar.checkbox("Enable Auto-Refresh", value=True, help="Automatically run pipeline every 5 minutes")
st.session_state.auto_refresh = auto_refresh

# Get current sport data
current_data = all_data[sport_choice.lower()]
if current_data.empty:
    st.error(f"ERROR: No {sport_choice} data found. Run the pipeline first!")
    st.stop()

# Define helper functions
def get_moj_favored_bets(row, delta_threshold, max_moj_odds, max_pin_odds, min_quality, sport_type):
    """Find MoJ favored betting opportunities for a match (MoJ odds > Pin odds)"""
    if row.get('match_quality', 0) < min_quality:
        return None
    
    bets = []
    
    if sport_type == 'tennis':
        # Tennis uses player_1 and player_2
        if (pd.notna(row.get('moj_player1_odds')) and pd.notna(row.get('pin_player1_odds')) and 
            row['moj_player1_odds'] <= max_moj_odds and row['pin_player1_odds'] <= max_pin_odds and
            row['moj_player1_odds'] - row['pin_player1_odds'] >= delta_threshold):
            delta = row['moj_player1_odds'] - row['pin_player1_odds']
            bets.append(('P1', row['player_1'], row['moj_player1_odds'], row['pin_player1_odds'], delta))
        
        if (pd.notna(row.get('moj_player2_odds')) and pd.notna(row.get('pin_player2_odds')) and 
            row['moj_player2_odds'] <= max_moj_odds and row['pin_player2_odds'] <= max_pin_odds and
            row['moj_player2_odds'] - row['pin_player2_odds'] >= delta_threshold):
            delta = row['moj_player2_odds'] - row['pin_player2_odds']
            bets.append(('P2', row['player_2'], row['moj_player2_odds'], row['pin_player2_odds'], delta))
    else:
        # Check home team (MoJ home vs Pin home)
        if (pd.notna(row.get('moj_home_odds')) and pd.notna(row.get('pin_home_odds')) and 
            row['moj_home_odds'] <= max_moj_odds and row['pin_home_odds'] <= max_pin_odds and
            row['moj_home_odds'] - row['pin_home_odds'] >= delta_threshold):
            delta = row['moj_home_odds'] - row['pin_home_odds']
            bets.append(('HOME', row['home'], row['moj_home_odds'], row['pin_home_odds'], delta))
        
        # Check draw (only for soccer)
        if sport_type == 'soccer' and (pd.notna(row.get('moj_draw_odds')) and pd.notna(row.get('pin_draw_odds')) and 
            row['moj_draw_odds'] <= max_moj_odds and row['pin_draw_odds'] <= max_pin_odds and
            row['moj_draw_odds'] - row['pin_draw_odds'] >= delta_threshold):
            delta = row['moj_draw_odds'] - row['pin_draw_odds']
            bets.append(('DRAW', 'Draw', row['moj_draw_odds'], row['pin_draw_odds'], delta))
        
        # Check away team (MoJ away vs Pin away)
        if (pd.notna(row.get('moj_away_odds')) and pd.notna(row.get('pin_away_odds')) and 
            row['moj_away_odds'] <= max_moj_odds and row['pin_away_odds'] <= max_pin_odds and
            row['moj_away_odds'] - row['pin_away_odds'] >= delta_threshold):
            delta = row['moj_away_odds'] - row['pin_away_odds']
            bets.append(('AWAY', row['away'], row['moj_away_odds'], row['pin_away_odds'], delta))
    
    if not bets:
        return None
    # Return bet with highest delta (biggest advantage)
    return max(bets, key=lambda x: x[4])

def get_best_bet(row, min_ev, max_moj_odds, max_pin_odds, min_quality, sport_type):
    """Find the best EV bet for a match"""
    if row.get('match_quality', 0) < min_quality:
        return None
    
    bets = []
    
    if sport_type == 'tennis':
        # Tennis uses player_1 and player_2
        if (pd.notna(row.get('ev_player1_per_100')) and row['ev_player1_per_100'] >= min_ev and
            row.get('moj_player1_odds', 999) <= max_moj_odds and row.get('pin_player1_odds', 999) <= max_pin_odds):
            bets.append(('P1', row['player_1'], row['moj_player1_odds'], row['ev_player1_per_100']))
        
        if (pd.notna(row.get('ev_player2_per_100')) and row['ev_player2_per_100'] >= min_ev and
            row.get('moj_player2_odds', 999) <= max_moj_odds and row.get('pin_player2_odds', 999) <= max_pin_odds):
            bets.append(('P2', row['player_2'], row['moj_player2_odds'], row['ev_player2_per_100']))
    else:
        # Check home team
        if (pd.notna(row.get('ev_home_per_100')) and row['ev_home_per_100'] >= min_ev and
            row.get('moj_home_odds', 999) <= max_moj_odds and row.get('pin_home_odds', 999) <= max_pin_odds):
            bets.append(('HOME', row['home'], row['moj_home_odds'], row['ev_home_per_100']))
        
        # Check draw (only for soccer)
        if sport_type == 'soccer' and (pd.notna(row.get('ev_draw_per_100')) and row['ev_draw_per_100'] >= min_ev and
            row.get('moj_draw_odds', 999) <= max_moj_odds and row.get('pin_draw_odds', 999) <= max_pin_odds):
            bets.append(('DRAW', 'Draw', row['moj_draw_odds'], row['ev_draw_per_100']))
        
        # Check away team
        if (pd.notna(row.get('ev_away_per_100')) and row['ev_away_per_100'] >= min_ev and
            row.get('moj_away_odds', 999) <= max_moj_odds and row.get('pin_away_odds', 999) <= max_pin_odds):
            bets.append(('AWAY', row['away'], row['moj_away_odds'], row['ev_away_per_100']))
    
    if not bets:
        return None
    # Return bet with highest EV
    return max(bets, key=lambda x: x[3])

# Color coding function
def color_ev(val):
    """Color code cells based on EV value"""
    if pd.isna(val):
        return 'background-color: #f8f9fa; color: #6c757d'
    if val > 5:
        return 'background-color: #065f46; color: white'
    elif val > 2:
        return 'background-color: #fef3c7; color: #92400e'
    elif val > 0:
        return 'background-color: #d1fae5; color: #065f46'
    elif val < -2:
        return 'background-color: #fce7f3; color: #831843'
    else:
        return 'background-color: #f8f9fa; color: #6c757d'

# Sidebar filters
st.sidebar.header("Filter Settings")
st.sidebar.markdown("Adjust criteria to refine results")

# MoJ Favored Section
st.sidebar.subheader("MoJ Favored Matches")
moj_delta_threshold = st.sidebar.slider("Minimum Odds Difference", 0.0, 3.5, 0.30, 0.05)
moj_min_quality = st.sidebar.slider("Min Match Quality (MoJ Favored)", 0, 100, 85, 5)
max_moj_odds_moj_favored = st.sidebar.slider("Max MoJ Odds (MoJ Favored)", 1.0, 20.0, 10.0, 0.5, key="max_moj_moj_favored")
max_pin_odds_moj_favored = st.sidebar.slider("Max Pinnacle Odds (MoJ Favored)", 1.0, 20.0, 10.0, 0.5, key="max_pin_moj_favored")

st.sidebar.markdown("---")

# EV Section
st.sidebar.subheader("Expected Value (EV) Filters")
min_ev = st.sidebar.slider("Minimum EV %", -10.0, 20.0, 0.0, 0.5)
min_match_quality = st.sidebar.slider("Min Match Quality (EV)", 0, 100, 80, 5)
max_moj_odds_ev = st.sidebar.slider("Max MoJ Odds (EV)", 1.0, 20.0, 10.0, 0.5, key="max_moj_ev")
max_pin_odds_ev = st.sidebar.slider("Max Pinnacle Odds (EV)", 1.0, 20.0, 10.0, 0.5, key="max_pin_ev")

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

st.sidebar.markdown("**Max Odds for Complete Comparison:**")
max_moj_odds_complete = st.sidebar.slider("Max MoJ Odds (Complete)", 1.0, 20.0, 10.0, 0.5, key="max_moj_complete")
max_pin_odds_complete = st.sidebar.slider("Max Pinnacle Odds (Complete)", 1.0, 20.0, 10.0, 0.5, key="max_pin_complete")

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
if sport_choice == "Basketball":
    view_mode = st.sidebar.radio(
        "Select View",
        ["Top Opportunities (EV)", "MoJ Favored Matches", "Point Spreads", "Complete Comparison", "All Views"],
        index=4
    )
else:
    view_mode = st.sidebar.radio(
        "Select View",
        ["Top Opportunities (EV)", "MoJ Favored Matches", "Complete Comparison", "All Views"],
        index=3
    )

# Summary metrics
st.header("Summary Statistics")
col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Total Matches", len(current_data))
with col2:
    # Count positive EV matches
    positive_ev_count = 0
    for idx, row in current_data.iterrows():
        bet = get_best_bet(row, min_ev, max_moj_odds_ev, max_pin_odds_ev, min_match_quality, sport_choice.lower())
        if bet:
            positive_ev_count += 1
    st.metric("Positive EV Bets", positive_ev_count)
with col3:
    # Count MoJ favored matches with current settings
    moj_favored_count = 0
    for idx, row in current_data.iterrows():
        bet = get_moj_favored_bets(row, moj_delta_threshold, max_moj_odds_moj_favored, max_pin_odds_moj_favored, moj_min_quality, sport_choice.lower())
        if bet:
            moj_favored_count += 1
    st.metric("MoJ Favored Matches", moj_favored_count)
with col4:
    # Calculate average EV
    ev_values = []
    for idx, row in current_data.iterrows():
        if sport_choice.lower() == 'tennis':
            if pd.notna(row.get('ev_player1_per_100')):
                ev_values.append(row['ev_player1_per_100'])
            if pd.notna(row.get('ev_player2_per_100')):
                ev_values.append(row['ev_player2_per_100'])
        elif sport_choice.lower() == 'soccer':
            # Soccer has home, draw, away
            if pd.notna(row.get('ev_home_per_100')):
                ev_values.append(row['ev_home_per_100'])
            if pd.notna(row.get('ev_away_per_100')):
                ev_values.append(row['ev_away_per_100'])
            if pd.notna(row.get('ev_draw_per_100')):
                ev_values.append(row['ev_draw_per_100'])
        else:
            # Other sports (hockey, basketball, football) only have home and away
            if pd.notna(row.get('ev_home_per_100')):
                ev_values.append(row['ev_home_per_100'])
            if pd.notna(row.get('ev_away_per_100')):
                ev_values.append(row['ev_away_per_100'])
    
    avg_ev = sum(ev_values) / len(ev_values) if ev_values else 0
    st.metric("Average EV", f"{avg_ev:.1f}%")
with col5:
    # Calculate average match quality
    avg_quality = current_data.get('match_quality', pd.Series([0])).mean() if not current_data.empty else 0
    st.metric("Avg Match Quality", f"{avg_quality:.0f}%")

st.markdown("---")

# ============================================================================
# DISPLAY SECTIONS
# ============================================================================

# Top Opportunities (EV) Section
if view_mode in ["Top Opportunities (EV)", "All Views"]:
    st.header("Top Betting Opportunities (Expected Value)")
    st.markdown(f"**Filter:** EV ≥ {min_ev}%, Quality ≥ {min_match_quality}%, Max Odds: MoJ ≤ {max_moj_odds_ev}, Pin ≤ {max_pin_odds_ev}")
    
    # Get filtered opportunities
    opportunities = []
    for idx, row in current_data.iterrows():
        bet = get_best_bet(row, min_ev, max_moj_odds_ev, max_pin_odds_ev, min_match_quality, sport_choice.lower())
        if bet:
            # Format match display based on sport type
            if sport_choice.lower() == 'tennis':
                match_display = f"{row['player_1']} vs {row['player_2']}"
                # Use moj_tournament for cleaner league display, fallback to tournament
                league_display = row.get('moj_tournament', row.get('league', 'N/A'))
            else:
                match_display = f"{row['home']} vs {row['away']}"
                league_display = row['league']
            
            opportunities.append({
                'Date & Time': row.get('match_datetime_utc', 'N/A'),
                'League': league_display,
                'Match': match_display,
                'Best Bet': f"{bet[0]}: {bet[1]}",
                'MoJ Odds': f"{bet[2]:.2f}",
                'EV %': f"{bet[3]:.2f}%"
            })
    
    if opportunities:
        df_opportunities = pd.DataFrame(opportunities)
        st.dataframe(df_opportunities, width='stretch', hide_index=True)
        st.success(f"Found {len(opportunities)} {sport_choice.lower()} opportunities with positive EV!")
    else:
        st.info("No filtered opportunities found. All comparisons may have negative EV.")
    
    st.markdown("---")

# MoJ Favored Matches Section
if view_mode in ["MoJ Favored Matches", "All Views"]:
    st.header("MoJ Favored Matches")
    st.markdown(f"**Filter:** MoJ Odds - Pin Odds ≥ {moj_delta_threshold}, Quality ≥ {moj_min_quality}%, Max Odds: MoJ ≤ {max_moj_odds_moj_favored}, Pin ≤ {max_pin_odds_moj_favored}")
    
    # Get MoJ favored matches
    moj_favored_bets = []
    for idx, row in current_data.iterrows():
        bet = get_moj_favored_bets(row, moj_delta_threshold, max_moj_odds_moj_favored, max_pin_odds_moj_favored, moj_min_quality, sport_choice.lower())
        if bet:
            # Format match display based on sport type
            if sport_choice.lower() == 'tennis':
                match_display = f"{row['player_1']} vs {row['player_2']}"
                # Use moj_tournament for cleaner league display, fallback to tournament
                league_display = row.get('moj_tournament', row.get('league', 'N/A'))
            else:
                match_display = f"{row['home']} vs {row['away']}"
                league_display = row['league']
            
            moj_favored_bets.append({
                'Date & Time': row.get('match_datetime_utc', 'N/A'),
                'League': league_display,
                'Match': match_display,
                'Bet Type': bet[1],
                'MoJ Odds': f"{bet[2]:.2f}",
                'Pin Odds': f"{bet[3]:.2f}",
                'Delta': f"{bet[4]:.2f}"
            })
    
    if moj_favored_bets:
        df_moj_favored = pd.DataFrame(moj_favored_bets)
        st.dataframe(df_moj_favored, width='stretch', hide_index=True)
        st.success(f"Found {len(moj_favored_bets)} MoJ favored opportunities")
    else:
        st.info("No MoJ favored matches found with current criteria.")
    
    st.markdown("---")

# Point Spreads Section (Basketball only)
if sport_choice == "Basketball" and view_mode in ["Point Spreads", "All Views"]:
    st.header("Point Spreads - Side-by-Side Comparison")
    st.markdown("**Shows MoJ spreads with matching Pinnacle spreads for the same games**")
    
    # Load the comparison data that already has matches
    df_spreads_all, df_spreads_filtered = load_basketball_spreads_data()
    
    if df_spreads_all is None or df_spreads_all.empty:
        st.warning("No spreads comparison data available. Run `python compare_driver_basketball.py` to generate spreads data.")
    else:
        # Check if data has the new format with separate handicaps
        if 'pin_handicap' in df_spreads_all.columns and 'moj_handicap' in df_spreads_all.columns:
            # Display matched spreads with both handicaps
            spreads_display_cols = [
                'league', 'home', 'away', 
                'moj_handicap', 'moj_home_spread_odds', 'moj_away_spread_odds',
                'pin_handicap', 'pin_home_spread_odds', 'pin_away_spread_odds'
            ]
            
            df_spreads_display = df_spreads_all[spreads_display_cols].copy()
            
            # Rename columns for display
            df_spreads_display.columns = [
                'League', 'Home', 'Away',
                'MoJ Handicap', 'MoJ Home Odds', 'MoJ Away Odds',
                'Pin Handicap', 'Pin Home Odds', 'Pin Away Odds'
            ]
            
            # Format and display
            styled_spreads = df_spreads_display.style.format({
                'MoJ Handicap': '{:+.1f}',
                'MoJ Home Odds': '{:.2f}',
                'MoJ Away Odds': '{:.2f}',
                'Pin Handicap': '{:+.1f}',
                'Pin Home Odds': '{:.2f}',
                'Pin Away Odds': '{:.2f}'
            })
            
            st.dataframe(styled_spreads, width='stretch', hide_index=True)
            st.caption(f"Displaying {len(df_spreads_display)} matched spreads")
            
            # Add explanation
            with st.expander("Understanding Point Spreads Comparison"):
                st.markdown("""
                **Point Spread Explained:**
                - The **Handicap** column shows the point spread for each site
                - **Positive handicap** (+X): Team gets X points added to their final score
                - **Negative handicap** (-X): Team must win by more than X points
                - **Example**: If Home has -7.5, they must win by more than 7.5 points for the bet to win
                
                **How to Read This Table:**
                - **MoJ Handicap/Odds**: The spread and odds from Mise-o-jeu
                - **Pin Handicap/Odds**: The spread and odds from Pinnacle for the SAME game
                - **Compare handicaps**: Different handicaps between sites can indicate value
                - **Compare odds**: Even with same handicap, odds may differ
                """)
        else:
            # Old format - show error
            st.error("⚠️ Spreads data is in old format. Please regenerate by running:")
            st.code("python compare_driver_basketball.py", language="bash")
            st.info("The new format shows handicaps from BOTH sites side-by-side for matched games.")
    
    st.markdown("---")

# Complete Comparison Table Section
if view_mode in ["Complete Comparison", "All Views"]:
    st.header("Complete Comparison Table")
    st.markdown(f"**Showing:** {', '.join(ev_categories)} | **Max Odds:** MoJ ≤ {max_moj_odds_complete}, Pin ≤ {max_pin_odds_complete}")
    
    # Filter data based on EV categories and max odds
    # Create boolean masks for each column, handling missing columns
    if sport_choice.lower() == 'tennis':
        moj_p1_mask = (current_data['moj_player1_odds'] <= max_moj_odds_complete) if 'moj_player1_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        pin_p1_mask = (current_data['pin_player1_odds'] <= max_pin_odds_complete) if 'pin_player1_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        moj_p2_mask = (current_data['moj_player2_odds'] <= max_moj_odds_complete) if 'moj_player2_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        pin_p2_mask = (current_data['pin_player2_odds'] <= max_pin_odds_complete) if 'pin_player2_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        
        df_filtered = current_data[moj_p1_mask & pin_p1_mask & moj_p2_mask & pin_p2_mask].copy()
    else:
        moj_home_mask = (current_data['moj_home_odds'] <= max_moj_odds_complete) if 'moj_home_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        pin_home_mask = (current_data['pin_home_odds'] <= max_pin_odds_complete) if 'pin_home_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        moj_away_mask = (current_data['moj_away_odds'] <= max_moj_odds_complete) if 'moj_away_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        pin_away_mask = (current_data['pin_away_odds'] <= max_pin_odds_complete) if 'pin_away_odds' in current_data.columns else pd.Series([True] * len(current_data), index=current_data.index)
        
        df_filtered = current_data[moj_home_mask & pin_home_mask & moj_away_mask & pin_away_mask].copy()
    
    # Apply EV category filters
    ev_mask = pd.Series([False] * len(df_filtered), index=df_filtered.index)
    
    for idx, row in df_filtered.iterrows():
        # Check if any bet type matches the selected EV categories
        if sport_choice.lower() == 'tennis':
            p1_ev = row.get('ev_player1_per_100')
            p2_ev = row.get('ev_player2_per_100')
            ev_values = [p1_ev, p2_ev]
        elif sport_choice.lower() == 'soccer':
            # Soccer has home, draw, away
            home_ev = row.get('ev_home_per_100')
            away_ev = row.get('ev_away_per_100')
            draw_ev = row.get('ev_draw_per_100')
            ev_values = [home_ev, away_ev, draw_ev]
        else:
            # Other sports (hockey, basketball, football) only have home and away
            home_ev = row.get('ev_home_per_100')
            away_ev = row.get('ev_away_per_100')
            ev_values = [home_ev, away_ev]
        
        for ev_val in ev_values:
            # Skip None/NaN values
            if pd.isna(ev_val):
                continue
            if ev_val > 5 and "Excellent (>5%)" in ev_categories:
                ev_mask[idx] = True
                break
            elif 2 < ev_val <= 5 and "Very Good (2-5%)" in ev_categories:
                ev_mask[idx] = True
                break
            elif 0 < ev_val <= 2 and "Positive (0-2%)" in ev_categories:
                ev_mask[idx] = True
                break
            elif -2 <= ev_val <= 0 and "Neutral (-2% to 0%)" in ev_categories:
                ev_mask[idx] = True
                break
            elif ev_val < -2 and "Negative (<-2%)" in ev_categories:
                ev_mask[idx] = True
                break
    
    df_display = df_filtered[ev_mask].copy()
    
    # Only show data if EV categories are selected
    # If no EV categories selected, show empty DataFrame (respect user's filter choice)
    
    if not df_display.empty:
        
        if sport_choice.lower() == 'soccer':
            # Check which columns exist
            available_cols = []
            col_mapping = {}
            
            if 'match_datetime_utc' in df_display.columns:
                available_cols.append('match_datetime_utc')
                col_mapping['match_datetime_utc'] = 'Date & Time'
            
            # Only add basic columns if they exist
            if 'league' in df_display.columns:
                available_cols.append('league')
                col_mapping['league'] = 'League'
            if 'home' in df_display.columns:
                available_cols.append('home')
                col_mapping['home'] = 'Home'
            if 'away' in df_display.columns:
                available_cols.append('away')
                col_mapping['away'] = 'Away'
            
            # Add odds columns that exist
            if 'pin_home_odds' in df_display.columns:
                available_cols.append('pin_home_odds')
                col_mapping['pin_home_odds'] = 'Pin Home'
            if 'pin_draw_odds' in df_display.columns:
                available_cols.append('pin_draw_odds')
                col_mapping['pin_draw_odds'] = 'Pin Draw'
            if 'pin_away_odds' in df_display.columns:
                available_cols.append('pin_away_odds')
                col_mapping['pin_away_odds'] = 'Pin Away'
            
            if 'moj_home_odds' in df_display.columns:
                available_cols.append('moj_home_odds')
                col_mapping['moj_home_odds'] = 'MoJ Home'
            if 'moj_draw_odds' in df_display.columns:
                available_cols.append('moj_draw_odds')
                col_mapping['moj_draw_odds'] = 'MoJ Draw'
            if 'moj_away_odds' in df_display.columns:
                available_cols.append('moj_away_odds')
                col_mapping['moj_away_odds'] = 'MoJ Away'
            
            # Add EV columns that exist
            if 'ev_home_per_100' in df_display.columns:
                available_cols.append('ev_home_per_100')
                col_mapping['ev_home_per_100'] = 'EV Home %'
            if 'ev_draw_per_100' in df_display.columns:
                available_cols.append('ev_draw_per_100')
                col_mapping['ev_draw_per_100'] = 'EV Draw %'
            if 'ev_away_per_100' in df_display.columns:
                available_cols.append('ev_away_per_100')
                col_mapping['ev_away_per_100'] = 'EV Away %'
            
            # Only proceed if we have at least some columns
            if available_cols:
                df_display = df_display[available_cols].copy()
                df_display.columns = [col_mapping[col] for col in available_cols]
            else:
                st.error("No displayable columns found in the data")
                df_display = pd.DataFrame()
        elif sport_choice.lower() == 'tennis':
            # Tennis has different column names
            available_cols = []
            col_mapping = {}
            
            if 'match_datetime_utc' in df_display.columns:
                available_cols.append('match_datetime_utc')
                col_mapping['match_datetime_utc'] = 'Date & Time'
            
            # Tennis uses moj_tournament for cleaner league display, fallback to tournament
            if 'moj_tournament' in df_display.columns:
                available_cols.append('moj_tournament')
                col_mapping['moj_tournament'] = 'League'
            elif 'tournament' in df_display.columns:
                available_cols.append('tournament')
                col_mapping['tournament'] = 'League'
            if 'player_1' in df_display.columns:
                available_cols.append('player_1')
                col_mapping['player_1'] = 'Player 1'
            if 'player_2' in df_display.columns:
                available_cols.append('player_2')
                col_mapping['player_2'] = 'Player 2'
            
            # Tennis odds columns
            if 'pin_player1_odds' in df_display.columns:
                available_cols.append('pin_player1_odds')
                col_mapping['pin_player1_odds'] = 'Pin P1'
            if 'pin_player2_odds' in df_display.columns:
                available_cols.append('pin_player2_odds')
                col_mapping['pin_player2_odds'] = 'Pin P2'
            
            if 'moj_player1_odds' in df_display.columns:
                available_cols.append('moj_player1_odds')
                col_mapping['moj_player1_odds'] = 'MoJ P1'
            if 'moj_player2_odds' in df_display.columns:
                available_cols.append('moj_player2_odds')
                col_mapping['moj_player2_odds'] = 'MoJ P2'
            
            # Tennis EV columns
            if 'ev_player1_per_100' in df_display.columns:
                available_cols.append('ev_player1_per_100')
                col_mapping['ev_player1_per_100'] = 'EV P1 %'
            if 'ev_player2_per_100' in df_display.columns:
                available_cols.append('ev_player2_per_100')
                col_mapping['ev_player2_per_100'] = 'EV P2 %'
            
            # Only proceed if we have at least some columns
            if available_cols:
                df_display = df_display[available_cols].copy()
                df_display.columns = [col_mapping[col] for col in available_cols]
            else:
                st.error("No displayable columns found in the tennis data")
                df_display = pd.DataFrame()
        else:
            # For other sports (basketball, hockey - 2-way markets)
            available_cols = []
            col_mapping = {}
            
            if 'match_datetime_utc' in df_display.columns:
                available_cols.append('match_datetime_utc')
                col_mapping['match_datetime_utc'] = 'Date & Time'
            
            # Only add basic columns if they exist
            if 'league' in df_display.columns:
                available_cols.append('league')
                col_mapping['league'] = 'League'
            if 'home' in df_display.columns:
                available_cols.append('home')
                col_mapping['home'] = 'Home'
            if 'away' in df_display.columns:
                available_cols.append('away')
                col_mapping['away'] = 'Away'
            
            # Add odds columns that exist
            if 'pin_home_odds' in df_display.columns:
                available_cols.append('pin_home_odds')
                col_mapping['pin_home_odds'] = 'Pin Home'
            if 'pin_away_odds' in df_display.columns:
                available_cols.append('pin_away_odds')
                col_mapping['pin_away_odds'] = 'Pin Away'
            
            if 'moj_home_odds' in df_display.columns:
                available_cols.append('moj_home_odds')
                col_mapping['moj_home_odds'] = 'MoJ Home'
            if 'moj_away_odds' in df_display.columns:
                available_cols.append('moj_away_odds')
                col_mapping['moj_away_odds'] = 'MoJ Away'
            
            # Add EV columns that exist
            if 'ev_home_per_100' in df_display.columns:
                available_cols.append('ev_home_per_100')
                col_mapping['ev_home_per_100'] = 'EV Home %'
            if 'ev_away_per_100' in df_display.columns:
                available_cols.append('ev_away_per_100')
                col_mapping['ev_away_per_100'] = 'EV Away %'
            
            # Only proceed if we have at least some columns
            if available_cols:
                df_display = df_display[available_cols].copy()
                df_display.columns = [col_mapping[col] for col in available_cols]
            else:
                st.error("No displayable columns found in the data")
                df_display = pd.DataFrame()
        
        # Apply styling
        ev_cols = [col for col in df_display.columns if 'EV' in col]
        if ev_cols:
            styled_df = df_display.style.map(
                color_ev,
                subset=ev_cols
            ).format({
                col: '{:.2f}' for col in df_display.columns if any(x in col for x in ['Pin', 'MoJ', 'EV'])
            })
        else:
            styled_df = df_display.style.format({
                col: '{:.2f}' for col in df_display.columns if any(x in col for x in ['Pin', 'MoJ', 'EV'])
            })
        
        st.dataframe(styled_df, width='stretch', hide_index=True)
        st.caption(f"Displaying {len(df_display)} of {len(current_data)} total matches")
    else:
        if not ev_categories:
            st.info("Please select at least one EV category to display matches.")
        else:
            st.info("No matches match the selected EV categories and odds filters.")

# Footer
st.markdown("---")
st.caption("Use individual sport dashboards in ../dashboards/ for debugging and additional features")

# Auto-refresh mechanism
if st.session_state.get('auto_refresh', True):
    if should_run_pipeline():
        # If it's time to run pipeline, refresh immediately
        st.rerun()
    
    # Add auto-refresh every 30 seconds to check for updates
    placeholder = st.empty()
    time.sleep(30)
    st.rerun()