# compare_driver.py
import os, pathlib
import pandas as pd
from datetime import datetime
from core.fetch_pinnacle import load_soccer_league as pin_load
from core.fetch_moj import load_soccer_league as moj_load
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


def compare_soccer(league_code: str, league_name: str, tz_local="America/Toronto"):
    pin = pin_load(league_code)  # Pinnacle CSV
    moj = moj_load(league_name, tz_local)  # MoJ CSV

    # match rows
    pairs = pair_rows(pin, moj, min_score=90, time_tol_hours=48)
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

    for i, j, score in pairs:
        pr, mr = pin.iloc[i], moj.iloc[j]

        # Build Pinnacle odds dict (omit missing draw for 2-way markets)
        pin_odds = {
            "H": safe_float(pr.home_odds),
            "D": safe_float(pr.draw_odds),
            "A": safe_float(pr.away_odds),
        }
        pin_odds = {k: v for k, v in pin_odds.items() if v is not None}

        # Step 1–3: implied probabilities, no-vig
        ip = implied_probs_from_odds(pin_odds)
        p_nv = no_vig_probs(ip)

        # MoJ odds (safe conversion)
        moj_home = safe_float(mr.home_odds)
        moj_draw = safe_float(mr.draw_odds)
        moj_away = safe_float(mr.away_odds)

        # EVs (your spreadsheet logic)
        ev_h = ev_rate(p_nv.get("H", 0.0), moj_home) if moj_home else None
        ev_d = ev_rate(p_nv.get("D", 0.0), moj_draw) if "D" in p_nv and moj_draw else None
        ev_a = ev_rate(p_nv.get("A", 0.0), moj_away) if moj_away else None

        row = {
            "league": pr.league,
            "match_datetime_utc": pr.match_datetime_utc,
            "home": pr.home,
            "away": pr.away,
            "pin_home_odds": pin_odds.get("H"),
            "pin_draw_odds": pin_odds.get("D"),
            "pin_away_odds": pin_odds.get("A"),
            "pin_home_prob_nv": p_nv.get("H", 0.0),
            "pin_draw_prob_nv": p_nv.get("D", 0.0) if "D" in p_nv else None,
            "pin_away_prob_nv": p_nv.get("A", 0.0),
            "moj_home_odds": moj_home,
            "moj_draw_odds": moj_draw,
            "moj_away_odds": moj_away,
            "ev_home": ev_h,
            "ev_draw": ev_d,
            "ev_away": ev_a,
            "ev_home_per_100": ev_per_100(p_nv.get("H", 0.0), moj_home)
            if moj_home
            else None,
            "ev_draw_per_100": ev_per_100(p_nv.get("D", 0.0), moj_draw)
            if moj_draw and "D" in p_nv
            else None,
            "ev_away_per_100": ev_per_100(p_nv.get("A", 0.0), moj_away)
            if moj_away
            else None,
            "match_quality": score,
            "notes": "",
        }
        rows.append(row)

    if not rows:
        print("\n[WARNING] No matching rows found between Pinnacle and MoJ data!")
        print(f"  Pinnacle has {len(pin)} matches")
        print(f"  MoJ has {len(moj)} matches")
        print("  Check if team names or match times align.\n")
        # Return empty dataframe with correct columns
        df = pd.DataFrame(columns=['league', 'match_datetime_utc', 'home', 'away'])
    else:
        df = pd.DataFrame(rows).sort_values(["match_datetime_utc", "league"])

    # --- compute deltas (before rounding) ---
    if not df.empty:
        df["delta_home"] = df["moj_home_odds"].astype(float) - df["pin_home_odds"].astype(float)
        if "pin_draw_odds" in df:
            df["delta_draw"] = df["moj_draw_odds"].astype(float) - df["pin_draw_odds"].astype(float)
        else:
            df["delta_draw"] = pd.NA
        df["delta_away"] = df["moj_away_odds"].astype(float) - df["pin_away_odds"].astype(float)

    # --- round numbers for presentation ---
    numeric_cols = [
        "pin_home_odds",
        "pin_draw_odds",
        "pin_away_odds",
        "pin_home_prob_nv",
        "pin_draw_prob_nv",
        "pin_away_prob_nv",
        "moj_home_odds",
        "moj_draw_odds",
        "moj_away_odds",
        "ev_home",
        "ev_draw",
        "ev_away",
        "ev_home_per_100",
        "ev_draw_per_100",
        "ev_away_per_100",
        "delta_home",
        "delta_draw",
        "delta_away",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").round(3)

    # --- output paths ---
    script_dir = pathlib.Path(__file__).parent.resolve()
    outdir = script_dir / "output" / "soccer"
    full_path = outdir / "comparison_soccer_moneyline.csv"
    write_csv_atomic(df, full_path)

    # --- filtered view (MoJ ≤ 5.0, Δ≥0.30, EV>0, match_quality≥90) ---
    if not df.empty:
        def keep_side(odds_moj, delta, ev):
            try:
                return float(odds_moj) <= 5.0 and float(delta) >= 0.30 and float(ev) > 0
            except Exception:
                return False

        mask = (
            df.apply(lambda r: keep_side(r["moj_home_odds"], r["delta_home"], r["ev_home"]), axis=1)
            | df.apply(lambda r: keep_side(r.get("moj_draw_odds"), r.get("delta_draw"), r.get("ev_draw")), axis=1)
            | df.apply(lambda r: keep_side(r["moj_away_odds"], r["delta_away"], r["ev_away"]), axis=1)
        ) & (df["match_quality"] >= 90)

        filtered_path = outdir / "comparison_soccer_moneyline_filtered.csv"
        write_csv_atomic(df[mask], filtered_path)

    print(f"Wrote {full_path.resolve()} with {len(df)} rows.")
    return df


if __name__ == "__main__":
    compare_soccer("EPL", "Premier League")
