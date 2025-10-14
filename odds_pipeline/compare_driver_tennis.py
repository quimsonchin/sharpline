# compare_driver_tennis.py
import os, pathlib
import pandas as pd
from datetime import datetime
from core.fetch_pinnacle import load_soccer_league as pin_load
from core.moj_scrapers.fetch_moj_tennis import load_all_tennis_tournaments as moj_load_all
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


def compare_all_tennis(tz_local="America/Toronto"):
    """
    Compare ALL Pinnacle tennis odds against ALL MoJ tennis odds.
    Tennis is 2-way markets only (no draw) - Player A vs Player B.
    """
    # Load ALL tennis from Pinnacle
    print("[INFO] Fetching Pinnacle tennis odds...")
    pin = pin_load("TENNIS")  # Gets all tennis matches
    
    # Load ALL tennis tournaments from MoJ (read from the saved CSV file)
    script_dir = pathlib.Path(__file__).parent.resolve()
    moj_csv = script_dir / "sports_data" / "tennis" / "moj_all_tennis.csv"
    
    if not moj_csv.exists():
        raise RuntimeError(f"MoJ tennis data not found at {moj_csv}. Run fetch_moj_tennis.py first!")
    
    moj = pd.read_csv(moj_csv)
    print(f"[compare] Loaded {len(pin)} Pinnacle matches and {len(moj)} MoJ matches")

    # match rows (use tennis-specific matching - order-agnostic)
    pairs = pair_rows(pin, moj, min_score=80, time_tol_hours=72, is_tennis=True)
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

        # Build Pinnacle odds dict (2-way market only - no draw in tennis)
        pin_odds = {
            "H": safe_float(pr.home_odds),
            "A": safe_float(pr.away_odds),
        }
        pin_odds = {k: v for k, v in pin_odds.items() if v is not None}

        # Step 1–3: implied probabilities, no-vig
        ip = implied_probs_from_odds(pin_odds)
        p_nv = no_vig_probs(ip)

        # MoJ odds (safe conversion) - tennis has no draw
        moj_home = safe_float(mr.home_odds)
        moj_away = safe_float(mr.away_odds)

        # Handle flipped matches: swap home/away odds if players are flipped
        if is_flipped:
            # For flipped matches, we need to compare MoJ player 1 vs Pinnacle player 2, and vice versa
            ev_h = ev_rate(p_nv.get("A", 0.0), moj_home) if moj_home else None  # MoJ player 1 vs Pin player 2
            ev_a = ev_rate(p_nv.get("H", 0.0), moj_away) if moj_away else None  # MoJ player 2 vs Pin player 1
        else:
            # Normal orientation: MoJ player 1 vs Pin player 1, MoJ player 2 vs Pin player 2
            ev_h = ev_rate(p_nv.get("H", 0.0), moj_home) if moj_home else None
            ev_a = ev_rate(p_nv.get("A", 0.0), moj_away) if moj_away else None

        # Handle player names for flipped matches
        if is_flipped:
            # For flipped matches, show MoJ player names (since MoJ data is what we're betting on)
            player_1 = mr.home  # MoJ player 1
            player_2 = mr.away  # MoJ player 2
        else:
            # Normal orientation - use Pinnacle player names as reference
            player_1 = pr.home  # Use Pinnacle player names as reference
            player_2 = pr.away

        # For flipped matches, we need to swap Pinnacle odds to match MoJ player orientation
        if is_flipped:
            # MoJ player 1 corresponds to Pinnacle player 2
            # MoJ player 2 corresponds to Pinnacle player 1
            pin_player1_display = pin_odds.get("A")  # MoJ player 1 = Pin player 2
            pin_player2_display = pin_odds.get("H")  # MoJ player 2 = Pin player 1
        else:
            # Normal orientation
            pin_player1_display = pin_odds.get("H")
            pin_player2_display = pin_odds.get("A")

        row = {
            "tournament": pr.league,  # In tennis, "league" is actually the tournament
            "moj_tournament": mr.league,
            "match_datetime_utc": pr.match_datetime_utc,
            "player_1": player_1,
            "player_2": player_2,
            "pin_player1_odds": pin_player1_display,
            "pin_player2_odds": pin_player2_display,
            "pin_player1_prob_nv": p_nv.get("A", 0.0) if is_flipped else p_nv.get("H", 0.0),
            "pin_player2_prob_nv": p_nv.get("H", 0.0) if is_flipped else p_nv.get("A", 0.0),
            "moj_player1_odds": moj_home,
            "moj_player2_odds": moj_away,
            "ev_player1": ev_h,
            "ev_player2": ev_a,
            "ev_player1_per_100": ev_per_100(p_nv.get("A", 0.0), moj_home) if is_flipped and moj_home else ev_per_100(p_nv.get("H", 0.0), moj_home) if moj_home else None,
            "ev_player2_per_100": ev_per_100(p_nv.get("H", 0.0), moj_away) if is_flipped and moj_away else ev_per_100(p_nv.get("A", 0.0), moj_away) if moj_away else None,
            "match_quality": score,
            "notes": "",
        }
        rows.append(row)

    if not rows:
        print("\n[WARNING] No matching rows found between Pinnacle and MoJ tennis data!")
        print(f"  Pinnacle has {len(pin)} matches")
        print(f"  MoJ has {len(moj)} matches")
        print("  Check if player names or match times align.\n")
        # Return empty dataframe with correct columns
        df = pd.DataFrame(columns=['tournament', 'match_datetime_utc', 'player_1', 'player_2'])
    else:
        df = pd.DataFrame(rows).sort_values(["match_datetime_utc", "tournament"])

    # --- compute deltas (before rounding) ---
    if not df.empty:
        df["delta_player1"] = df["moj_player1_odds"].astype(float) - df["pin_player1_odds"].astype(float)
        df["delta_player2"] = df["moj_player2_odds"].astype(float) - df["pin_player2_odds"].astype(float)

    # --- round numbers for presentation ---
    numeric_cols = [
        "pin_player1_odds",
        "pin_player2_odds",
        "pin_player1_prob_nv",
        "pin_player2_prob_nv",
        "moj_player1_odds",
        "moj_player2_odds",
        "ev_player1",
        "ev_player2",
        "ev_player1_per_100",
        "ev_player2_per_100",
        "delta_player1",
        "delta_player2",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").round(3)

    # --- output paths ---
    script_dir = pathlib.Path(__file__).parent.resolve()
    outdir = script_dir / "sports_data" / "tennis"
    full_path = outdir / "comparison_tennis_moneyline.csv"
    write_csv_atomic(df, full_path)

    # --- filtered view (MoJ ≤ 5.0, Δ≥0.30, EV>0, match_quality≥90) ---
    if not df.empty:
        def keep_side(odds_moj, delta, ev):
            try:
                return float(odds_moj) <= 5.0 and float(delta) >= 0.30 and float(ev) > 0
            except Exception:
                return False

        mask = (
            df.apply(lambda r: keep_side(r["moj_player1_odds"], r["delta_player1"], r["ev_player1"]), axis=1)
            | df.apply(lambda r: keep_side(r["moj_player2_odds"], r["delta_player2"], r["ev_player2"]), axis=1)
        ) & (df["match_quality"] >= 90)

        filtered_path = outdir / "comparison_tennis_moneyline_filtered.csv"
        write_csv_atomic(df[mask], filtered_path)

    print(f"Wrote {full_path.resolve()} with {len(df)} rows.")
    return df


if __name__ == "__main__":
    print("MoJ vs Pinnacle Tennis Odds Comparison")
    print("="*60)
    print("\nThis will compare ALL MoJ tennis tournaments against ALL Pinnacle tennis odds.")
    print("Make sure you've run fetch_moj_tennis.py first to generate moj_all_tennis.csv\n")
    
    compare_all_tennis()

