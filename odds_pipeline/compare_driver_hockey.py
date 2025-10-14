# compare_driver_hockey.py
import os, pathlib
import pandas as pd
from datetime import datetime
from core.fetch_pinnacle import load_soccer_league as pin_load
from core.moj_scrapers.fetch_moj_hockey import load_all_hockey_leagues as moj_load_all
from core.ev import implied_probs_from_odds, no_vig_probs, ev_rate, ev_per_100
from core.matcher import pair_rows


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


def compare_all_hockey(tz_local="America/Toronto"):
    """
    Compare ALL Pinnacle hockey odds against ALL MoJ hockey odds.
    Both provide 2-way moneyline (including OT/SO), no draw.
    """
    # Load ALL hockey from Pinnacle
    print("[INFO] Fetching Pinnacle hockey odds...")
    print("[NOTE] Comparing 2-way moneyline markets (includes OT/SO)")
    pin = pin_load("HOCKEY")  # Gets all hockey matches (2-way markets)
    
    # Load ALL hockey leagues from MoJ (read from the saved CSV file)
    script_dir = pathlib.Path(__file__).parent.resolve()
    moj_csv = script_dir / "sports_data" / "hockey" / "moj_all_leagues.csv"
    
    if not moj_csv.exists():
        raise RuntimeError(f"MoJ hockey data not found at {moj_csv}. Run fetch_moj_hockey.py first!")
    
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

        # Build Pinnacle odds dict (2-way market only - Pinnacle hockey has no draw)
        pin_odds = {
            "H": safe_float(pr.home_odds),
            "A": safe_float(pr.away_odds),
        }
        pin_odds = {k: v for k, v in pin_odds.items() if v is not None}

        # Step 1–3: implied probabilities, no-vig (2-way calculation)
        ip = implied_probs_from_odds(pin_odds)
        p_nv = no_vig_probs(ip)

        # MoJ odds (safe conversion)
        # NOTE: MoJ has 3-way regulation markets, but we only use home/away for comparison
        moj_home = safe_float(mr.home_odds)
        moj_away = safe_float(mr.away_odds)
        moj_draw = safe_float(mr.draw_odds)  # Keep for display, but not used in EV calc

        # Handle flipped matches: swap home/away odds if teams are flipped  
        # Hockey is 2-way (no draw in EV calculation)
        if is_flipped:
            # For flipped matches, we need to compare MoJ home vs Pinnacle away, and MoJ away vs Pinnacle home
            ev_h = ev_rate(p_nv.get("A", 0.0), moj_home) if moj_home else None  # MoJ home vs Pin away
            ev_a = ev_rate(p_nv.get("H", 0.0), moj_away) if moj_away else None  # MoJ away vs Pin home
        else:
            # Normal orientation: MoJ home vs Pin home, MoJ away vs Pin away
            ev_h = ev_rate(p_nv.get("H", 0.0), moj_home) if moj_home else None
            ev_a = ev_rate(p_nv.get("A", 0.0), moj_away) if moj_away else None
        
        # Draw EV not calculated (different market types - MoJ 3-way reg vs Pin 2-way w/ OT)
        ev_d = None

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
            "moj_draw_odds": moj_draw,  # Display only - not used in EV (different market)
            "ev_home": ev_h,
            "ev_away": ev_a,
            "ev_home_per_100": ev_per_100(p_nv.get("A", 0.0), moj_home) if is_flipped and moj_home else ev_per_100(p_nv.get("H", 0.0), moj_home) if moj_home else None,
            "ev_away_per_100": ev_per_100(p_nv.get("H", 0.0), moj_away) if is_flipped and moj_away else ev_per_100(p_nv.get("A", 0.0), moj_away) if moj_away else None,
            "match_quality": score,
            "notes": "Pinnacle & MoJ: 2-way moneyline (w/ OT/SO)",
        }
        rows.append(row)

    if not rows:
        print("\n[WARNING] No matching rows found between Pinnacle and MoJ hockey data!")
        print(f"  Pinnacle has {len(pin)} matches")
        print(f"  MoJ has {len(moj)} matches")
        print("  Check if team names or match times align.\n")
        # Return empty dataframe with correct columns
        df = pd.DataFrame(columns=['league', 'match_datetime_utc', 'home', 'away'])
    else:
        df = pd.DataFrame(rows).sort_values(["match_datetime_utc", "league"])

    # --- compute deltas (before rounding) ---
    # Only home/away (2-way markets) - draw not compared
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
        "moj_draw_odds",  # Display only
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
    outdir = script_dir / "sports_data" / "hockey"
    full_path = outdir / "comparison_hockey_moneyline.csv"
    write_csv_atomic(df, full_path)

    # --- filtered view (MoJ ≤ 5.0, Δ≥0.30, EV>0, match_quality≥90) ---
    # Hockey: 2-way markets only (home/away)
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

        filtered_path = outdir / "comparison_hockey_moneyline_filtered.csv"
        write_csv_atomic(df[mask], filtered_path)

    print(f"Wrote {full_path.resolve()} with {len(df)} rows.")
    return df


if __name__ == "__main__":
    print("MoJ vs Pinnacle Hockey Odds Comparison")
    print("="*60)
    print("\nThis will compare ALL MoJ hockey leagues against ALL Pinnacle hockey odds.")
    print("Make sure you've run fetch_moj_hockey.py first to generate moj_all_leagues.csv")
    print()
    print("NOTE: Both sources use 2-way moneyline (includes OT/SO)")
    print()
    
    compare_all_hockey()
