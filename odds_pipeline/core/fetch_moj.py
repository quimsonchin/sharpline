# core/fetch_moj.py
from pathlib import Path
from typing import Dict, Any, List
import os, requests, pandas as pd
from core.normalize import to_utc

# ENV variables (optional):
#   MOJ_API_KEY  -> if MOJ has an API key requirement
#   MOJ_API_URL  -> base URL for MOJ API
#
# Example (PowerShell):
#   $env:MOJ_API_KEY="your_api_key_here"
#   $env:MOJ_API_URL="https://api.moj.com"

MOJ_API_KEY = os.getenv("MOJ_API_KEY")
MOJ_API_URL = os.getenv("MOJ_API_URL", "https://api.moj.example.com")  # Update with real URL

# Map league names to MOJ's identifiers
LEAGUE_MAP = {
    "Premier League": {"id": "premier-league", "sport": "soccer"},
    "La Liga": {"id": "la-liga", "sport": "soccer"},
    "Bundesliga": {"id": "bundesliga", "sport": "soccer"},
    # Add more leagues as needed
}

def _headers() -> Dict[str, str]:
    """Build headers for MOJ API requests."""
    headers = {
        "accept": "application/json",
        "user-agent": "SportingOddsComp/1.0"
    }
    if MOJ_API_KEY:
        headers["Authorization"] = f"Bearer {MOJ_API_KEY}"
    return headers

def _get(session: requests.Session, path: str, params: Dict[str, Any] | None = None) -> Any:
    """Make GET request to MOJ API."""
    url = f"{MOJ_API_URL}{path}"
    r = session.get(url, headers=_headers(), params=params, timeout=20)
    r.raise_for_status()
    return r.json()

def _normalize_to_df(items: List[Dict[str, Any]], league_name: str, tz_local: str) -> pd.DataFrame:
    """
    Normalize MOJ API response to expected schema:
      league, match_datetime_utc, home, away, home_odds, draw_odds, away_odds, source="moj"
    """
    rows = []
    for ev in items or []:
        # Adjust field names based on actual MOJ API response
        home = ev.get("homeTeam") or ev.get("home") or ev.get("team1")
        away = ev.get("awayTeam") or ev.get("away") or ev.get("team2")
        
        # Handle datetime - could be local time or UTC
        start_time = ev.get("matchTime") or ev.get("startTime") or ev.get("datetime")
        
        # Get moneyline odds
        odds = ev.get("odds") or ev.get("moneyline") or {}
        if isinstance(odds, dict):
            home_odds = odds.get("home") or odds.get("1")
            draw_odds = odds.get("draw") or odds.get("X") or odds.get("x")
            away_odds = odds.get("away") or odds.get("2")
        else:
            home_odds = draw_odds = away_odds = None

        # Convert datetime
        try:
            # If API returns local time, convert to UTC
            if start_time:
                dt_series = pd.Series([start_time])
                dt = to_utc(dt_series, tz_local).iloc[0]
            else:
                dt = pd.NaT
        except Exception:
            dt = pd.NaT

        if home and away and home_odds is not None and away_odds is not None:
            rows.append({
                "league": league_name,
                "match_datetime_utc": dt,
                "home": home,
                "away": away,
                "home_odds": float(home_odds),
                "draw_odds": float(draw_odds) if draw_odds else None,
                "away_odds": float(away_odds),
                "source": "moj",
            })

    return pd.DataFrame(rows)

def _fetch_league(session: requests.Session, league_name: str, tz_local: str) -> pd.DataFrame:
    """
    Fetch odds from MOJ API for a specific league.
    Adjust the endpoint path and params based on actual MOJ API documentation.
    """
    meta = LEAGUE_MAP.get(league_name)
    if not meta:
        raise RuntimeError(f"No LEAGUE_MAP entry for league '{league_name}'. Add one in core/fetch_moj.py")

    # Example params - adjust based on actual API
    params = {
        "league": meta["id"],
        "sport": meta["sport"],
        "market": "moneyline",
    }

    # Example path - adjust based on actual API
    # Common patterns: /api/odds, /v1/matches, /odds/upcoming
    path = "/api/odds"

    data = _get(session, path, params=params)

    # Handle different response formats
    items = data.get("matches") or data.get("games") or data.get("events") or (data if isinstance(data, list) else [])
    return _normalize_to_df(items, league_name, tz_local)

def load_soccer_league(league_name: str, tz_local: str = "America/Toronto", save_raw: bool = True) -> pd.DataFrame:
    """
    Public entry called by compare_driver. Fetches odds from MoJ API.
    
    Args:
        league_name: League name (e.g., "Premier League")
        tz_local: Local timezone for datetime conversion
        save_raw: If True, saves the raw API response to data/raw/ directory
    
    Returns:
        DataFrame with MoJ odds data
        
    Raises:
        RuntimeError: If API URL is not configured or API call fails
    """
    if not MOJ_API_URL or "example.com" in MOJ_API_URL:
        raise RuntimeError("MOJ_API_URL not configured. Set MOJ_API_URL environment variable.")

    root = Path(__file__).resolve().parents[1]
    raw_dir = root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    with requests.Session() as s:
        df = _fetch_league(s, league_name, tz_local)

    if df.empty:
        raise RuntimeError("MOJ API returned 0 rows")

    if save_raw and not df.empty:
        league_slug = league_name.lower().replace(" ", "_")
        raw_csv = raw_dir / f"moj_{league_slug}.csv"
        df.to_csv(raw_csv, index=False)
        print(f"[fetch_moj] Saved raw data: {raw_csv.name}")

    print(f"[fetch_moj] API ok: {len(df)} rows")
    return df
