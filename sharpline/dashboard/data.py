# loads the comparison csvs and flattens them into one row per possible bet
# kept separate from app.py so it can be tested without streamlit
from datetime import datetime

import pandas as pd

from sharpline.paths import DATA_DIR

SPORTS = ["soccer", "basketball", "hockey", "tennis", "football"]


def _csv(sport: str, name: str):
    return DATA_DIR / sport / name


def load_raw(sport: str) -> pd.DataFrame:
    path = _csv(sport, f"comparison_{sport}_moneyline.csv")
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def to_bets(df: pd.DataFrame, sport: str) -> pd.DataFrame:
    """One row per outcome (home / draw / away, or player 1 / 2) instead of one per match."""
    if df.empty:
        return pd.DataFrame()

    # tennis uses player columns, everything else uses home/away (+ draw)
    if sport == "tennis":
        sides = [("player1", "player_1"), ("player2", "player_2")]
        left, right = "player_1", "player_2"
        league = df["moj_tournament"].fillna(df["tournament"]) if "moj_tournament" in df else df.get("tournament")
    else:
        sides = [("home", "home"), ("draw", None), ("away", "away")]
        left, right = "home", "away"
        league = df["league"]

    rows = []
    for side, name_col in sides:
        ev_col = f"ev_{side}_per_100"
        if ev_col not in df:
            continue
        part = pd.DataFrame({
            "Sport": sport.title(),
            "Time": pd.to_datetime(df["match_datetime_utc"], errors="coerce"),
            "League": league,
            "Match": df[left].astype(str) + " vs " + df[right].astype(str),
            "Pick": df[name_col] if name_col else "Draw",
            "Book odds": df.get(f"moj_{side}_odds"),
            "Sharp odds": df.get(f"pin_{side}_odds"),
            "Fair %": df.get(f"pin_{side}_prob_nv") * 100,
            "EV %": df[ev_col],
            "Quality": df.get("match_quality"),
        })
        rows.append(part)

    bets = pd.concat(rows, ignore_index=True)
    # drop outcomes that dont exist (like the draw in hockey)
    return bets.dropna(subset=["EV %", "Book odds", "Sharp odds"])


def load_bets(sports) -> pd.DataFrame:
    frames = [to_bets(load_raw(s), s) for s in sports]
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_spreads() -> pd.DataFrame:
    path = _csv("basketball", "comparison_basketball_spreads.csv")
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if "moj_handicap" not in df:
        return pd.DataFrame()
    return pd.DataFrame({
        "League": df["league"],
        "Match": df["home"] + " vs " + df["away"],
        "Book line": df["moj_handicap"],
        "Sharp line": df["pin_handicap"],
        "Book home": df["moj_home_spread_odds"],
        "Book away": df["moj_away_spread_odds"],
        "EV home %": df["ev_home_per_100"],
        "EV away %": df["ev_away_per_100"],
    })


def last_updated(sports):
    """When the newest comparison file was written, or None if theres no data yet."""
    times = [_csv(s, f"comparison_{s}_moneyline.csv") for s in sports]
    times = [p.stat().st_mtime for p in times if p.exists()]
    return datetime.fromtimestamp(max(times)) if times else None
