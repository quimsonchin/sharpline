import pandas as pd
from rapidfuzz import fuzz
from sharpline.core.normalize import clean_team, normalize_team_name

def pair_rows(pin_df, moj_df, min_score=80, time_tol_hours=72, is_tennis=False):
    """
    Match MoJ matches with Pinnacle matches.
    Strategy: For each MoJ match, find the best matching Pinnacle match by league and team names.
    Handles flipped home/away team orders between data sources.
    
    Args:
        is_tennis: If True, uses order-agnostic matching (tennis has no home/away)
    
    Returns list of tuples: (pinnacle_index, moj_index, match_score, is_flipped)
    """
    out = []
    used_pinnacle = set()  # Track which Pinnacle matches have been used
    print(f"[MATCHER] Starting matching process with {len(moj_df)} MoJ matches vs {len(pin_df)} Pinnacle matches")
    
    # Loop through MoJ matches first (these are what we want to bet on)
    for j, mr in moj_df.iterrows():
        best = None
        best_is_flipped = False
        
        # Search for matching Pinnacle match
        for i, pr in pin_df.iterrows():
            # Skip if this Pinnacle match already used
            if i in used_pinnacle:
                continue
                
            # First check if leagues match (if both have league info)
            league_match = True
            if 'league' in mr and 'league' in pr:
                if pd.notna(mr['league']) and pd.notna(pr['league']):
                    # Basic league matching - check if any part of the league names overlap
                    moj_league = str(mr['league']).lower()
                    pin_league = str(pr['league']).lower()
                    
                    # Skip league check for generic tennis categories (Men/Women/Mixed)
                    if moj_league not in ['men', 'women', 'mixed']:
                        # Special case: college football leagues
                        if ('american college' in moj_league or 'college' in moj_league) and 'ncaa' in pin_league:
                            league_match = True
                        elif 'ncaa' in moj_league and ('american college' in pin_league or 'college' in pin_league):
                            league_match = True
                        else:
                            # Allow partial matches (e.g., "Brazil Serie B" matches "Brazil - Serie B")
                            league_match = any(word in pin_league for word in moj_league.split() if len(word) > 2)
            
            if not league_match:
                continue
            
            # Calculate name similarity scores using normalization (includes aliases)
            moj_home_clean = normalize_team_name(mr["home"])
            moj_away_clean = normalize_team_name(mr["away"])
            pin_home_clean = normalize_team_name(pr["home"])
            pin_away_clean = normalize_team_name(pr["away"])
            
            if is_tennis:
                # For tennis: check if both players match (order-agnostic)
                # Match player 1 to either Pinnacle player
                p1_to_pin_h = fuzz.token_set_ratio(moj_home_clean, pin_home_clean)
                p1_to_pin_a = fuzz.token_set_ratio(moj_home_clean, pin_away_clean)
                
                # Match player 2 to the other Pinnacle player
                p2_to_pin_h = fuzz.token_set_ratio(moj_away_clean, pin_home_clean)
                p2_to_pin_a = fuzz.token_set_ratio(moj_away_clean, pin_away_clean)
                
                # Normal: MoJ P1→Pin P1, MoJ P2→Pin P2
                normal_score = (p1_to_pin_h + p2_to_pin_a) / 2
                # Flipped: MoJ P1→Pin P2, MoJ P2→Pin P1
                flipped_score = (p1_to_pin_a + p2_to_pin_h) / 2
                
                # Use the better match
                if flipped_score > normal_score:
                    score = flipped_score
                    is_flipped = True
                else:
                    score = normal_score
                    is_flipped = False
            else:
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
            pin_idx = best[1]
            out.append((pin_idx, best[2], int(best[0]), best_is_flipped))
            used_pinnacle.add(pin_idx)  # Mark this Pinnacle match as used
            # Log flipped matches for debugging
            if best_is_flipped and not is_tennis:
                # Only log flipped for non-tennis (for tennis, flipped is normal/expected)
                print(f"[MATCHER] FLIPPED MATCH: {mr['home']} vs {mr['away']} (MoJ) matches {pin_df.iloc[pin_idx]['away']} vs {pin_df.iloc[pin_idx]['home']} (Pinnacle)")
    
    print(f"[MATCHER] Found {len(out)} matches")
    return out
