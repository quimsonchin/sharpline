# compare_driver_basketball.py
import os, pathlib
import pandas as pd
from datetime import datetime
from core.fetch_pinnacle import load_soccer_league as pin_load, load_spreads as pin_load_spreads
from core.moj_scrapers.fetch_moj_basketball import load_all_basketball_leagues as moj_load_all
from core.ev import implied_probs_from_odds, no_vig_probs, ev_rate, ev_per_100
from core.matcher import pair_rows
from core.normalize import normalize_team_name
from rapidfuzz import fuzz


def write_csv_atomic(df: pd.DataFrame, path: pathlib.Path):
    """Atomic replace so the CSV is always rewritten."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        tmp.unlink()
    except FileNotFoundError:
        pass
    df.to_csv(tmp, index=False, mode="w", encoding="utf-8", lineterminator="\n")
    os.replace(tmp, path)


def compare_all_basketball(tz_local="America/Toronto"):
    """
    Compare ALL Pinnacle basketball odds against ALL MoJ basketball odds.
    Both provide 2-way moneyline (no draw/overtime in basketball moneyline).
    """
    # Load ALL basketball from Pinnacle
    print("[INFO] Fetching Pinnacle basketball odds...")
    print("[NOTE] Comparing 2-way moneyline markets (includes OT)")
    pin = pin_load("BASKETBALL")  # Gets all basketball matches (2-way markets)
    
    # Load ALL basketball leagues from MoJ (read from the saved CSV file)
    script_dir = pathlib.Path(__file__).parent.resolve()
    moj_csv = script_dir / "sports_data" / "basketball" / "moj_all_leagues.csv"
    
    if not moj_csv.exists():
        raise RuntimeError(f"MoJ basketball data not found at {moj_csv}. Run fetch_moj_basketball.py first!")
    
    moj = pd.read_csv(moj_csv)
    print(f"[compare] Loaded {len(pin)} Pinnacle matches and {len(moj)} MoJ matches")

    # match rows (lower min_score since team names might differ)
    pairs = pair_rows(pin, moj, min_score=80, time_tol_hours=72)
    rows = []

    def safe_float(val):
        """Convert to float safely, return None if invalid."""
        if pd.isna(val):
            return None
        try:
            val_str = str(val).strip()
            if not val_str:
                return None
            f = float(val_str)
            return f if f > 0 else None
        except (ValueError, TypeError):
            return None

    for i, j, score, is_flipped in pairs:
        pr, mr = pin.iloc[i], moj.iloc[j]

        # Build Pinnacle odds dict (2-way market only - Basketball has no draw)
        pin_odds = {
            "H": safe_float(pr.home_odds),
            "A": safe_float(pr.away_odds),
        }
        pin_odds = {k: v for k, v in pin_odds.items() if v is not None}

        # Step 1–3: implied probabilities, no-vig (2-way calculation)
        ip = implied_probs_from_odds(pin_odds)
        p_nv = no_vig_probs(ip)

        # MoJ odds (safe conversion)
        moj_home = safe_float(mr.home_odds)
        moj_away = safe_float(mr.away_odds)

        # Handle flipped matches: swap home/away odds if teams are flipped  
        # Basketball is 2-way (no draw)
        if is_flipped:
            # For flipped matches, we need to compare MoJ home vs Pinnacle away, and MoJ away vs Pinnacle home
            ev_h = ev_rate(p_nv.get("A", 0.0), moj_home) if moj_home else None  # MoJ home vs Pin away
            ev_a = ev_rate(p_nv.get("H", 0.0), moj_away) if moj_away else None  # MoJ away vs Pin home
        else:
            # Normal orientation: MoJ home vs Pin home, MoJ away vs Pin away
            ev_h = ev_rate(p_nv.get("H", 0.0), moj_home) if moj_home else None
            ev_a = ev_rate(p_nv.get("A", 0.0), moj_away) if moj_away else None

        # Handle team names for flipped matches
        if is_flipped:
            # For flipped matches, show MoJ team names (since MoJ data is what we're betting on)
            home_team = mr.home  # MoJ home team
            away_team = mr.away  # MoJ away team
        else:
            # Normal orientation - use Pinnacle team names as reference
            home_team = pr.home  # Use Pinnacle team names as reference
            away_team = pr.away

        # For flipped matches, we need to swap Pinnacle odds to match MoJ team orientation
        if is_flipped:
            # MoJ home team corresponds to Pinnacle away team
            # MoJ away team corresponds to Pinnacle home team
            pin_home_display = pin_odds.get("A")  # MoJ home = Pin away
            pin_away_display = pin_odds.get("H")  # MoJ away = Pin home
        else:
            # Normal orientation
            pin_home_display = pin_odds.get("H")
            pin_away_display = pin_odds.get("A")

        row = {
            "league": pr.league,
            "moj_league": mr.league,
            "match_datetime_utc": pr.match_datetime_utc,
            "home": home_team,
            "away": away_team,
            "pin_home_odds": pin_home_display,
            "pin_away_odds": pin_away_display,
            "pin_home_prob_nv": p_nv.get("A", 0.0) if is_flipped else p_nv.get("H", 0.0),
            "pin_away_prob_nv": p_nv.get("H", 0.0) if is_flipped else p_nv.get("A", 0.0),
            "moj_home_odds": moj_home,
            "moj_away_odds": moj_away,
            "ev_home": ev_h,
            "ev_away": ev_a,
            "ev_home_per_100": ev_per_100(p_nv.get("A", 0.0), moj_home) if is_flipped and moj_home else ev_per_100(p_nv.get("H", 0.0), moj_home) if moj_home else None,
            "ev_away_per_100": ev_per_100(p_nv.get("H", 0.0), moj_away) if is_flipped and moj_away else ev_per_100(p_nv.get("A", 0.0), moj_away) if moj_away else None,
            "match_quality": score,
            "notes": "Pinnacle & MoJ: 2-way moneyline (w/ OT)",
        }
        rows.append(row)

    if not rows:
        print("\n[WARNING] No matching rows found between Pinnacle and MoJ basketball data!")
        print(f"  Pinnacle has {len(pin)} matches")
        print(f"  MoJ has {len(moj)} matches")
        print("  Check if team names or match times align.\n")
        # Return empty dataframe with correct columns
        df = pd.DataFrame(columns=['league', 'match_datetime_utc', 'home', 'away'])
    else:
        df = pd.DataFrame(rows).sort_values(["match_datetime_utc", "league"])

    # --- compute deltas (before rounding) ---
    # Only home/away (2-way markets)
    if not df.empty:
        df["delta_home"] = df["moj_home_odds"].astype(float) - df["pin_home_odds"].astype(float)
        df["delta_away"] = df["moj_away_odds"].astype(float) - df["pin_away_odds"].astype(float)

    # --- round numbers for presentation ---
    numeric_cols = [
        "pin_home_odds",
        "pin_away_odds",
        "pin_home_prob_nv",
        "pin_away_prob_nv",
        "moj_home_odds",
        "moj_away_odds",
        "ev_home",
        "ev_away",
        "ev_home_per_100",
        "ev_away_per_100",
        "delta_home",
        "delta_away",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").round(3)

    # --- output paths ---
    script_dir = pathlib.Path(__file__).parent.resolve()
    outdir = script_dir / "sports_data" / "basketball"
    full_path = outdir / "comparison_basketball_moneyline.csv"
    write_csv_atomic(df, full_path)

    # --- filtered view (MoJ ≤ 5.0, Δ≥0.30, EV>0, match_quality≥90) ---
    # Basketball: 2-way markets only (home/away)
    if not df.empty:
        def keep_side(odds_moj, delta, ev):
            try:
                return float(odds_moj) <= 5.0 and float(delta) >= 0.30 and float(ev) > 0
            except Exception:
                return False

        mask = (
            df.apply(lambda r: keep_side(r["moj_home_odds"], r["delta_home"], r["ev_home"]), axis=1)
            | df.apply(lambda r: keep_side(r["moj_away_odds"], r["delta_away"], r["ev_away"]), axis=1)
        ) & (df["match_quality"] >= 90)

        filtered_path = outdir / "comparison_basketball_moneyline_filtered.csv"
        write_csv_atomic(df[mask], filtered_path)

    print(f"Wrote {full_path.resolve()} with {len(df)} rows.")
    return df


def match_spreads(pin_df, moj_df, handicap_tolerance=0.5, min_team_score=80):
    """
    Match MoJ spread bets with Pinnacle spread bets.
    
    Args:
        pin_df: Pinnacle spreads DataFrame
        moj_df: MoJ spreads DataFrame
        handicap_tolerance: Max difference in handicap lines (default 0.5 points)
        min_team_score: Minimum fuzzy match score for team names
    
    Returns:
        List of tuples: (pinnacle_index, moj_index, match_score, is_flipped)
    """
    matches = []
    used_pinnacle = set()
    
    print(f"[MATCHER] Matching {len(moj_df)} MoJ spreads vs {len(pin_df)} Pinnacle spreads")
    
    for j, mr in moj_df.iterrows():
        best = None
        best_is_flipped = False
        
        # Normalize team names
        moj_home_clean = normalize_team_name(mr["home"])
        moj_away_clean = normalize_team_name(mr["away"])
        moj_handicap = mr["handicap"]
        
        for i, pr in pin_df.iterrows():
            if i in used_pinnacle:
                continue
            
            pin_home_clean = normalize_team_name(pr["home"])
            pin_away_clean = normalize_team_name(pr["away"])
            pin_handicap = abs(pr["handicap"])  # Use absolute value for comparison
            
            # Check if handicaps are similar (within tolerance) - compare absolute values
            if abs(moj_handicap - pin_handicap) > handicap_tolerance:
                continue
            
            # Calculate team name match scores
            normal_score = (fuzz.token_set_ratio(moj_home_clean, pin_home_clean) + 
                          fuzz.token_set_ratio(moj_away_clean, pin_away_clean)) / 2
            
            flipped_score = (fuzz.token_set_ratio(moj_home_clean, pin_away_clean) + 
                           fuzz.token_set_ratio(moj_away_clean, pin_home_clean)) / 2
            
            # Choose better orientation
            if flipped_score > normal_score:
                score = flipped_score
                is_flipped = True
            else:
                score = normal_score
                is_flipped = False
            
            # Update best match
            if score >= min_team_score:
                if best is None or score > best[0]:
                    best = (score, i, j)
                    best_is_flipped = is_flipped
        
        # Add best match
        if best:
            matches.append((best[1], best[2], int(best[0]), best_is_flipped))
            used_pinnacle.add(best[1])
    
    print(f"[MATCHER] Found {len(matches)} spread matches")
    return matches


def compare_basketball_spreads():
    """
    Compare ALL Pinnacle basketball spreads against ALL MoJ basketball spreads.
    """
    print("\n[INFO] Fetching Pinnacle basketball spreads...")
    pin = pin_load_spreads("BASKETBALL")
    
    # Load MoJ spreads
    script_dir = pathlib.Path(__file__).parent.resolve()
    moj_csv = script_dir / "sports_data" / "basketball" / "moj_all_spreads.csv"
    
    if not moj_csv.exists():
        print(f"[WARNING] MoJ spread data not found at {moj_csv}")
        print("[INFO] Run: python core/moj_scrapers/fetch_moj_basketball.py --spreads")
        return pd.DataFrame()
    
    moj = pd.read_csv(moj_csv)
    print(f"[compare] Loaded {len(pin)} Pinnacle spreads and {len(moj)} MoJ spreads")
    
    # Match spreads (lower threshold for spreads due to name variations)
    pairs = match_spreads(pin, moj, handicap_tolerance=0.5, min_team_score=70)
    rows = []
    
    def safe_float(val):
        """Convert to float safely, return None if invalid."""
        if pd.isna(val):
            return None
        try:
            val_str = str(val).strip()
            if not val_str:
                return None
            f = float(val_str)
            return f if f > 0 else None
        except (ValueError, TypeError):
            return None
    
    for i, j, score, is_flipped in pairs:
        pr, mr = pin.iloc[i], moj.iloc[j]
        
        # Spread betting is 2-way (home side or away side of spread)
        pin_home_odds = safe_float(pr.home_spread_odds)
        pin_away_odds = safe_float(pr.away_spread_odds)
        
        # Calculate no-vig probabilities for Pinnacle
        pin_odds = {"H": pin_home_odds, "A": pin_away_odds}
        pin_odds = {k: v for k, v in pin_odds.items() if v is not None}
        
        ip = implied_probs_from_odds(pin_odds)
        p_nv = no_vig_probs(ip)
        
        # MoJ spread odds
        moj_home_odds = safe_float(mr.home_spread_odds)
        moj_away_odds = safe_float(mr.away_spread_odds)
        
        # Calculate EV (spreads are 2-way bets)
        if is_flipped:
            ev_h = ev_rate(p_nv.get("A", 0.0), moj_home_odds) if moj_home_odds else None
            ev_a = ev_rate(p_nv.get("H", 0.0), moj_away_odds) if moj_away_odds else None
        else:
            ev_h = ev_rate(p_nv.get("H", 0.0), moj_home_odds) if moj_home_odds else None
            ev_a = ev_rate(p_nv.get("A", 0.0), moj_away_odds) if moj_away_odds else None
        
        # Team names
        if is_flipped:
            home_team = mr.home
            away_team = mr.away
        else:
            home_team = pr.home
            away_team = pr.away
        
        # Spread odds for display
        if is_flipped:
            pin_home_display = pin_odds.get("A")
            pin_away_display = pin_odds.get("H")
        else:
            pin_home_display = pin_odds.get("H")
            pin_away_display = pin_odds.get("A")
        
        row = {
            "league": pr.league,
            "moj_league": mr.league,
            "home": home_team,
            "away": away_team,
            "handicap": pr.handicap,
            "pin_home_spread_odds": pin_home_display,
            "pin_away_spread_odds": pin_away_display,
            "pin_home_prob_nv": p_nv.get("A", 0.0) if is_flipped else p_nv.get("H", 0.0),
            "pin_away_prob_nv": p_nv.get("H", 0.0) if is_flipped else p_nv.get("A", 0.0),
            "moj_home_spread_odds": moj_home_odds,
            "moj_away_spread_odds": moj_away_odds,
            "ev_home": ev_h,
            "ev_away": ev_a,
            "ev_home_per_100": ev_per_100(p_nv.get("A", 0.0), moj_home_odds) if is_flipped and moj_home_odds else ev_per_100(p_nv.get("H", 0.0), moj_home_odds) if moj_home_odds else None,
            "ev_away_per_100": ev_per_100(p_nv.get("H", 0.0), moj_away_odds) if is_flipped and moj_away_odds else ev_per_100(p_nv.get("A", 0.0), moj_away_odds) if moj_away_odds else None,
            "match_quality": score,
            "notes": "Point spread comparison",
        }
        rows.append(row)
    
    if not rows:
        print("\n[WARNING] No matching spreads found!")
        print(f"  Pinnacle has {len(pin)} spreads")
        print(f"  MoJ has {len(moj)} spreads")
        df = pd.DataFrame(columns=['league', 'home', 'away', 'handicap'])
    else:
        df = pd.DataFrame(rows).sort_values(["league", "handicap"])
    
    # Compute deltas
    if not df.empty:
        df["delta_home"] = df["moj_home_spread_odds"].astype(float) - df["pin_home_spread_odds"].astype(float)
        df["delta_away"] = df["moj_away_spread_odds"].astype(float) - df["pin_away_spread_odds"].astype(float)
    
    # Round numbers
    numeric_cols = [
        "handicap", "pin_home_spread_odds", "pin_away_spread_odds",
        "pin_home_prob_nv", "pin_away_prob_nv",
        "moj_home_spread_odds", "moj_away_spread_odds",
        "ev_home", "ev_away", "ev_home_per_100", "ev_away_per_100",
        "delta_home", "delta_away",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").round(3)
    
    # Output paths
    script_dir = pathlib.Path(__file__).parent.resolve()
    outdir = script_dir / "sports_data" / "basketball"
    full_path = outdir / "comparison_basketball_spreads.csv"
    write_csv_atomic(df, full_path)
    
    # Filtered view (positive EV, quality >= 90)
    if not df.empty:
        def keep_side(odds_moj, delta, ev):
            try:
                return float(odds_moj) <= 5.0 and float(delta) >= 0.10 and float(ev) > 0
            except Exception:
                return False
        
        mask = (
            df.apply(lambda r: keep_side(r["moj_home_spread_odds"], r["delta_home"], r["ev_home"]), axis=1)
            | df.apply(lambda r: keep_side(r["moj_away_spread_odds"], r["delta_away"], r["ev_away"]), axis=1)
        ) & (df["match_quality"] >= 90)
        
        filtered_path = outdir / "comparison_basketball_spreads_filtered.csv"
        write_csv_atomic(df[mask], filtered_path)
    
    print(f"Wrote {full_path.resolve()} with {len(df)} rows.")
    return df


if __name__ == "__main__":
    print("MoJ vs Pinnacle Basketball Odds Comparison")
    print("="*60)
    print("\nThis will compare basketball odds (moneyline AND spreads)")
    print("Make sure you've run:")
    print("  - python core/moj_scrapers/fetch_moj_basketball.py (for moneyline)")
    print("  - python core/moj_scrapers/fetch_moj_basketball.py --spreads (for spreads)")
    print()
    
    # Run moneyline comparison
    print("\n" + "="*60)
    print("MONEYLINE COMPARISON")
    print("="*60)
    compare_all_basketball()
    
    # Run spreads comparison
    print("\n" + "="*60)
    print("SPREADS COMPARISON")
    print("="*60)
    compare_basketball_spreads()
