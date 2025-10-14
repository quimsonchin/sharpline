import pandas as pd
from rapidfuzz import fuzz
from core.normalize import clean_team

def pair_rows(pin_df, moj_df, min_score=80, time_tol_hours=72):
    """
    Match MoJ matches with Pinnacle matches.
    Strategy: For each MoJ match, find the best matching Pinnacle match by league and team names.
    Handles flipped home/away team orders between data sources.
    
    Returns list of tuples: (pinnacle_index, moj_index, match_score, is_flipped)
    """
    out = []
    print(f"[MATCHER] Starting matching process with {len(moj_df)} MoJ matches vs {len(pin_df)} Pinnacle matches")
    
    # Loop through MoJ matches first (these are what we want to bet on)
    for j, mr in moj_df.iterrows():
        best = None
        best_is_flipped = False
        
        # Search for matching Pinnacle match
        for i, pr in pin_df.iterrows():
            # First check if leagues match (if both have league info)
            league_match = True
            if 'league' in mr and 'league' in pr:
                if pd.notna(mr['league']) and pd.notna(pr['league']):
                    # Basic league matching - check if any part of the league names overlap
                    moj_league = str(mr['league']).lower()
                    pin_league = str(pr['league']).lower()
                    # Allow partial matches (e.g., "Brazil Serie B" matches "Brazil - Serie B")
                    league_match = any(word in pin_league for word in moj_league.split() if len(word) > 2)
            
            if not league_match:
                continue
            
            # Calculate name similarity scores
            moj_home_clean = clean_team(mr["home"])
            moj_away_clean = clean_team(mr["away"])
            pin_home_clean = clean_team(pr["home"])
            pin_away_clean = clean_team(pr["away"])
            
            # Normal orientation: MoJ home vs Pin home, MoJ away vs Pin away
            normal_score = (fuzz.token_set_ratio(moj_home_clean, pin_home_clean) + 
                          fuzz.token_set_ratio(moj_away_clean, pin_away_clean)) / 2
            
            # Flipped orientation: MoJ home vs Pin away, MoJ away vs Pin home
            flipped_score = (fuzz.token_set_ratio(moj_home_clean, pin_away_clean) + 
                           fuzz.token_set_ratio(moj_away_clean, pin_home_clean)) / 2
            
            # Choose the better orientation
            if flipped_score > normal_score:
                score = flipped_score
                is_flipped = True
            else:
                score = normal_score
                is_flipped = False
            
            # Update best match if this is better (no datetime check)
            if score >= min_score:
                if best is None or score > best[0]:
                    best = (score, i, j)
                    best_is_flipped = is_flipped
        
        # Add the best match for this MoJ game
        if best:
            out.append((best[1], best[2], int(best[0]), best_is_flipped))
            # Log flipped matches for debugging
            if best_is_flipped:
                print(f"[MATCHER] FLIPPED MATCH: {mr['home']} vs {mr['away']} (MoJ) matches {pin_df.iloc[best[1]]['away']} vs {pin_df.iloc[best[1]]['home']} (Pinnacle)")
    
    print(f"[MATCHER] Found {len(out)} matches")
    return out
