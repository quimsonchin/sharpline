# compare_driver_hockey.py
import os, pathlib
import pandas as pd
from datetime import datetime
from core.fetch_pinnacle import load_soccer_league as pin_load
from core.fetch_moj_hockey import load_all_hockey_leagues as moj_load_all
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
    """
    # TODO: Implement hockey comparison logic
    # Similar to compare_all_soccer() in compare_driver_soccer.py
    # Key differences:
    # - Load from HOCKEY instead of SOCCER
    # - Read from moj_all_hockey.csv
    # - Output to output/hockey/
    # - Hockey can have 3-way markets (regulation time) or 2-way (including OT/SO)
    
    print("[INFO] Hockey comparison not yet implemented")
    print("[INFO] This will compare Pinnacle HOCKEY vs MoJ hockey data")
    pass


if __name__ == "__main__":
    print("MoJ vs Pinnacle Hockey Odds Comparison")
    print("="*60)
    print("\n[INFO] This comparison driver needs to be implemented")
    print("[INFO] It will follow the same pattern as soccer comparison")

