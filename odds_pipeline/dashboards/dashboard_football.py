"""
Streamlit Dashboard for MoJ vs Pinnacle Football Odds Comparison
Shows betting opportunities with positive Expected Value (EV)
"""
import streamlit as st
import pandas as pd
from pathlib import Path

# Page config
st.set_page_config(
    page_title="MoJ vs Pinnacle Football Odds Comparison",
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
    full_path = pipeline_dir / "sports_data" / "football" / "comparison_football_moneyline.csv"
    filtered_path = pipeline_dir / "sports_data" / "football" / "comparison_football_moneyline_filtered.csv"
    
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
    st.title("⚽ MoJ vs Pinnacle | Football Odds Comparison Dashboard")
    st.markdown("**Identify positive Expected Value (EV) betting opportunities**")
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

st.markdown("---")

if df_all is None:
    st.error("ERROR: No comparison data found. Run `python compare_driver_football.py` first!")
    st.stop()

# Define helper functions
def get_moj_favored_bets(row, delta_threshold, max_moj_odds, max_pin_odds, min_quality):
    """Find MoJ favored betting opportunities for a match (MoJ odds > Pin odds)"""
    if row['match_quality'] < min_quality:
        return None
    
    bets = []
    
    # Check home team (MoJ home vs Pin home)
    # MoJ favored means MoJ odds are HIGHER than Pinnacle odds (better value at MoJ)
    if (pd.notna(row['moj_home_odds']) and pd.notna(row['pin_home_odds']) and 
        row['moj_home_odds'] <= max_moj_odds and row['pin_home_odds'] <= max_pin_odds and
        row['moj_home_odds'] - row['pin_home_odds'] >= delta_threshold):
        delta = row['moj_home_odds'] - row['pin_home_odds']
        bets.append(('HOME', row['home'], row['moj_home_odds'], row['pin_home_odds'], delta))
    
    # Check draw (if available)
    if (pd.notna(row['moj_draw_odds']) and pd.notna(row['pin_draw_odds']) and 
        row['moj_draw_odds'] <= max_moj_odds and row['pin_draw_odds'] <= max_pin_odds and
        row['moj_draw_odds'] - row['pin_draw_odds'] >= delta_threshold):
        delta = row['moj_draw_odds'] - row['pin_draw_odds']
        bets.append(('DRAW', 'Draw', row['moj_draw_odds'], row['pin_draw_odds'], delta))
    
    # Check away team (MoJ away vs Pin away)
    if (pd.notna(row['moj_away_odds']) and pd.notna(row['pin_away_odds']) and 
        row['moj_away_odds'] <= max_moj_odds and row['pin_away_odds'] <= max_pin_odds and
        row['moj_away_odds'] - row['pin_away_odds'] >= delta_threshold):
        delta = row['moj_away_odds'] - row['pin_away_odds']
        bets.append(('AWAY', row['away'], row['moj_away_odds'], row['pin_away_odds'], delta))
    
    if not bets:
        return None
    # Return bet with highest delta (biggest advantage)
    return max(bets, key=lambda x: x[4])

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
        bet = get_moj_favored_bets(row, moj_delta_threshold, max_moj_odds_moj_favored, max_pin_odds_moj_favored, moj_min_quality)
        if bet:
            moj_favored_count += 1
    st.metric("MoJ Favored Bets", moj_favored_count)
with col4:
    if not df_all.empty:
        avg_ev_home = df_all['ev_home_per_100'].mean()
        avg_ev_away = df_all['ev_away_per_100'].mean()
        avg_ev = (avg_ev_home + avg_ev_away) / 2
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
    st.header("🎯 Top Betting Opportunities (Expected Value)")
    st.markdown("**Filter Criteria:** Based on EV filters + EV section max odds | Positive EV opportunities")

    if df_filtered is not None and not df_filtered.empty:
        # Apply additional filters from sidebar
        filtered_display = df_filtered[
            (df_filtered['match_quality'] >= min_match_quality)
        ].copy()
        
        # Find best EV for each match (home, draw, or away)
        def get_best_bet(row):
            bets = []
            # Check MoJ and Pin odds against respective max odds
            if (pd.notna(row['ev_home_per_100']) and row['ev_home_per_100'] >= min_ev and 
                row['moj_home_odds'] <= max_moj_odds_ev and 
                pd.notna(row.get('pin_home_odds')) and row['pin_home_odds'] <= max_pin_odds_ev):
                bets.append(('HOME', row['home'], row['moj_home_odds'], row['ev_home_per_100']))
            if (pd.notna(row['ev_draw_per_100']) and row['ev_draw_per_100'] >= min_ev and 
                row.get('moj_draw_odds', 999) <= max_moj_odds_ev and
                pd.notna(row.get('pin_draw_odds')) and row['pin_draw_odds'] <= max_pin_odds_ev):
                bets.append(('DRAW', 'Draw', row.get('moj_draw_odds'), row['ev_draw_per_100']))
            if (pd.notna(row['ev_away_per_100']) and row['ev_away_per_100'] >= min_ev and 
                row['moj_away_odds'] <= max_moj_odds_ev and
                pd.notna(row.get('pin_away_odds')) and row['pin_away_odds'] <= max_pin_odds_ev):
                bets.append(('AWAY', row['away'], row['moj_away_odds'], row['ev_away_per_100']))
            
            if not bets:
                return None
            # Return bet with highest EV
            return max(bets, key=lambda x: x[3])
        
        best_bets = []
        for idx, row in filtered_display.iterrows():
            bet = get_best_bet(row)
            if bet:
                bet_type, team, odds, ev = bet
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
                    'League': row['league'],
                    'Match': f"{row['home']} vs {row['away']}",
                    'Best Bet': f"{bet_type}: {team}",
                    'MoJ Home': f"{row['moj_home_odds']:.2f}" if pd.notna(row['moj_home_odds']) else "N/A",
                    'MoJ Draw': f"{row['moj_draw_odds']:.2f}" if pd.notna(row['moj_draw_odds']) else "N/A",
                    'MoJ Away': f"{row['moj_away_odds']:.2f}" if pd.notna(row['moj_away_odds']) else "N/A",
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
                width='stretch',
                hide_index=True
            )
            
            st.success(f"Found {len(best_bets)} betting opportunities matching criteria")
        else:
            st.info("No bets match current filter criteria. Adjust filters in sidebar to see more results.")
    else:
        st.info("No filtered opportunities found. All comparisons may have negative EV.")
    
    st.markdown("---")

# ============================================================================
# MOJ FAVORED MATCHES SECTION
# ============================================================================
if view_mode in ["MoJ Favored Matches", "All Views"]:
    st.header("💪 MoJ Favored Matches")
    st.markdown("**Criteria:** MoJ odds HIGHER than Pinnacle (better value) | MoJ odds - Pin odds ≥ threshold | MoJ odds ≤ max (MoJ Favored) | Pin odds ≤ max (MoJ Favored) | Match Quality ≥ threshold")

    moj_favored_bets = []
    for idx, row in df_all.iterrows():
        # Check if this match has any MoJ favored opportunities
        if row['match_quality'] < moj_min_quality:
            continue
        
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
        
        # Check each bet type (home, draw, away) for MoJ advantage and create separate rows
        # MoJ favored means MoJ odds are HIGHER than Pinnacle odds (better value at MoJ)
        if (pd.notna(row['moj_home_odds']) and pd.notna(row['pin_home_odds']) and 
            row['moj_home_odds'] <= max_moj_odds_moj_favored and row['pin_home_odds'] <= max_pin_odds_moj_favored and 
            row['moj_home_odds'] - row['pin_home_odds'] >= moj_delta_threshold):
            home_delta = row['moj_home_odds'] - row['pin_home_odds']
            moj_favored_bets.append({
                'Date & Time': formatted_datetime,
                'Pin League': row['league'],
                'MoJ League': row.get('moj_league', 'N/A'),
                'Match': f"{row['home']} vs {row['away']}",
                'Bet Type': row['home'],
                'MoJ Odds': f"{row['moj_home_odds']:.2f}",
                'Pin Odds': f"{row['pin_home_odds']:.2f}",
                'Delta': f"{home_delta:.2f}",
                'Match Quality': f"{row['match_quality']:.0f}%"
            })
        
        if (pd.notna(row['moj_draw_odds']) and pd.notna(row['pin_draw_odds']) and 
            row['moj_draw_odds'] <= max_moj_odds_moj_favored and row['pin_draw_odds'] <= max_pin_odds_moj_favored and 
            row['moj_draw_odds'] - row['pin_draw_odds'] >= moj_delta_threshold):
            draw_delta = row['moj_draw_odds'] - row['pin_draw_odds']
            moj_favored_bets.append({
                'Date & Time': formatted_datetime,
                'Pin League': row['league'],
                'MoJ League': row.get('moj_league', 'N/A'),
                'Match': f"{row['home']} vs {row['away']}",
                'Bet Type': 'Draw',
                'MoJ Odds': f"{row['moj_draw_odds']:.2f}",
                'Pin Odds': f"{row['pin_draw_odds']:.2f}",
                'Delta': f"{draw_delta:.2f}",
                'Match Quality': f"{row['match_quality']:.0f}%"
            })
        
        if (pd.notna(row['moj_away_odds']) and pd.notna(row['pin_away_odds']) and 
            row['moj_away_odds'] <= max_moj_odds_moj_favored and row['pin_away_odds'] <= max_pin_odds_moj_favored and 
            row['moj_away_odds'] - row['pin_away_odds'] >= moj_delta_threshold):
            away_delta = row['moj_away_odds'] - row['pin_away_odds']
            moj_favored_bets.append({
                'Date & Time': formatted_datetime,
                'Pin League': row['league'],
                'MoJ League': row.get('moj_league', 'N/A'),
                'Match': f"{row['home']} vs {row['away']}",
                'Bet Type': row['away'],
                'MoJ Odds': f"{row['moj_away_odds']:.2f}",
                'Pin Odds': f"{row['pin_away_odds']:.2f}",
                'Delta': f"{away_delta:.2f}",
                'Match Quality': f"{row['match_quality']:.0f}%"
            })

    if moj_favored_bets:
        df_moj_favored = pd.DataFrame(moj_favored_bets)
        
        # Color code by delta (bigger delta = better opportunity)
        def highlight_delta(val):
            styles = [''] * len(val)
            if val.name == 'Delta':  # Only highlight the Delta column
                for i, cell_val in enumerate(val):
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
            df_moj_favored.style.apply(highlight_delta, axis=0),
            width='stretch',
            hide_index=True
        )
        
        st.success(f"Found {len(moj_favored_bets)} MoJ favored opportunities")
    else:
        st.info("No MoJ favored matches found. Adjust filters in sidebar to see more results.")

# ============================================================================
# COMPLETE COMPARISON TABLE
# ============================================================================
if view_mode in ["Complete Comparison", "All Views"]:
    st.header("📊 Complete Comparison Table")
    if ev_categories:
        st.markdown(f"**Showing matches with EV in:** {', '.join(ev_categories)}")

    # Prepare display dataframe with datetime formatting
    display_cols = [
        'match_datetime_utc', 'league', 'home', 'away', 
        'pin_home_odds', 'pin_draw_odds', 'pin_away_odds',
        'moj_home_odds', 'moj_draw_odds', 'moj_away_odds',
        'ev_home_per_100', 'ev_draw_per_100', 'ev_away_per_100',
        'match_quality'
    ]

    df_display = df_all[display_cols].copy()

    # Format datetime column
    def format_datetime(dt_val):
        if pd.notna(dt_val) and dt_val != '':
            try:
                dt = pd.to_datetime(dt_val)
                return dt.strftime("%m/%d %H:%M")
            except:
                return str(dt_val)[:16] if len(str(dt_val)) > 16 else str(dt_val)
        else:
            return "TBD"

    df_display['match_datetime_utc'] = df_display['match_datetime_utc'].apply(format_datetime)

    # Apply filters (match quality and max odds for both bookmakers) BEFORE renaming columns
    mask = (
        (df_display['match_quality'] >= min_match_quality) &
        (
            # At least one bet type should meet the max odds criteria (either home, draw, or away)
            (
                ((df_display['moj_home_odds'] <= max_moj_odds_complete) & (df_display['pin_home_odds'] <= max_pin_odds_complete)) |
                ((df_display['moj_draw_odds'] <= max_moj_odds_complete) & (df_display['pin_draw_odds'] <= max_pin_odds_complete)) |
                ((df_display['moj_away_odds'] <= max_moj_odds_complete) & (df_display['pin_away_odds'] <= max_pin_odds_complete))
            )
        )
    )
    df_display = df_display[mask]
    
    # Drop the quality column before renaming and displaying
    df_display = df_display.drop(columns=['match_quality'])
    
    df_display.columns = [
        'Date & Time', 'League', 'Home', 'Away',
        'Pin Home', 'Pin Draw', 'Pin Away',
        'MoJ Home', 'MoJ Draw', 'MoJ Away',
        'EV Home %', 'EV Draw %', 'EV Away %'
    ]
    
    # Apply EV category filter
    if ev_categories:
        def matches_ev_category(row):
            """Check if any EV value in the row matches selected categories"""
            ev_values = [row['EV Home %'], row['EV Draw %'], row['EV Away %']]
            
            for ev in ev_values:
                if pd.isna(ev):
                    continue
                    
                # Check each selected category
                if "Excellent (>5%)" in ev_categories and ev > 5:
                    return True
                if "Very Good (2-5%)" in ev_categories and 2 <= ev <= 5:
                    return True
                if "Positive (0-2%)" in ev_categories and 0 < ev < 2:
                    return True
                if "Neutral (-2% to 0%)" in ev_categories and -2 <= ev <= 0:
                    return True
                if "Negative (<-2%)" in ev_categories and ev < -2:
                    return True
            
            return False
        
        df_display = df_display[df_display.apply(matches_ev_category, axis=1)]

    # Color code function with better readability
    def color_ev(val):
        try:
            if pd.isna(val):
                return ''
            if val > 5:
                return 'background-color: #065f46; color: white; font-weight: bold'
            elif val > 2:
                return 'background-color: #fef3c7; color: #92400e; font-weight: bold'
            elif val > 0:
                return 'background-color: #d1fae5; color: #065f46; font-weight: bold'
            elif val < -2:
                return 'background-color: #fce7f3; color: #831843; font-weight: bold'
            else:
                return 'background-color: #f9fafb; color: #374151; font-weight: normal'
        except:
            return ''

    # Apply styling
    styled_df = df_display.style.applymap(
        color_ev,
        subset=['EV Home %', 'EV Draw %', 'EV Away %']
    ).format({
        'Pin Home': '{:.2f}',
        'Pin Draw': '{:.2f}',
        'Pin Away': '{:.2f}',
        'MoJ Home': '{:.2f}',
        'MoJ Draw': '{:.2f}',
        'MoJ Away': '{:.2f}',
        'EV Home %': '{:.2f}',
        'EV Draw %': '{:.2f}',
        'EV Away %': '{:.2f}'
    })

    st.dataframe(styled_df, width='stretch', hide_index=True)

    st.caption(f"Displaying {len(df_display)} of {len(df_all)} total matches")

