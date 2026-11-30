# core/fetch_pinnacle.py
from pathlib import Path
from typing import Dict, Any, List
import os, requests, pandas as pd

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")  # set this in your terminal, dont commit it
RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST", "pinnacle-odds.p.rapidapi.com")

# Map league codes to Pinnacle's sport IDs
# Note: Pinnacle API uses sport_id for ALL leagues in that sport
# "EPL" returns ALL soccer matches (not just English Premier League)
# Sport IDs from /kit/v1/sports endpoint:
# Soccer=1, Tennis=2, Basketball=3, Hockey=4, Volleyball=5, American Football=7
LEAGUE_MAP = {
    "EPL": {"sport_id": 1, "sport": "soccer"},  # Returns ALL soccer leagues
    "SOCCER": {"sport_id": 1, "sport": "soccer"},  # Alias for EPL
    "BASKETBALL": {"sport_id": 3, "sport": "basketball"},
    "HOCKEY": {"sport_id": 4, "sport": "hockey"},
    "TENNIS": {"sport_id": 2, "sport": "tennis"},
    "VOLLEYBALL": {"sport_id": 5, "sport": "volleyball"},
    "FOOTBALL": {"sport_id": 7, "sport": "football"},  # American Football (NFL, CFL, NCAAF)
    "NFL": {"sport_id": 7, "sport": "football"},  # Alias for American Football
}

def _headers() -> Dict[str, str]:
    if not RAPIDAPI_KEY:
        raise RuntimeError("RAPIDAPI_KEY not set. Set your RapidAPI key in env.")
    return {
        "x-rapidapi-key": RAPIDAPI_KEY,
        "x-rapidapi-host": RAPIDAPI_HOST,
        "accept": "application/json",
    }

def _get(session: requests.Session, path: str, params: Dict[str, Any] | None = None) -> Any:
    # Most RapidAPI endpoints look like: https://{host}/{path}
    url = f"https://{RAPIDAPI_HOST}{path}"
    r = session.get(url, headers=_headers(), params=params, timeout=20)
    r.raise_for_status()
    return r.json()

def _normalize_to_df(items: List[Dict[str, Any]], league_code: str) -> pd.DataFrame:
    """
    Normalize Pinnacle API response to expected schema:
      league, match_datetime_utc, home, away, home_odds, draw_odds, away_odds, source="pinnacle"
    
    Pinnacle API structure:
    - events[].home, events[].away (team names)
    - events[].starts (ISO datetime)
    - events[].periods.num_0.money_line (full match odds)
    """
    rows = []
    for ev in items or []:
        # Extract team names
        home = ev.get("home")
        away = ev.get("away")
        
        # Extract datetime
        start_iso = ev.get("starts")
        
        # Extract league name
        league_name = ev.get("league_name", league_code)
        
        # Extract odds from periods.num_0 (full match)
        periods = ev.get("periods", {})
        match_period = periods.get("num_0", {})
        money_line = match_period.get("money_line")
        
        # Parse moneyline odds
        home_odds = None
        draw_odds = None
        away_odds = None
        
        if money_line and isinstance(money_line, dict):
            home_odds = money_line.get("home")
            draw_odds = money_line.get("draw")  # Will be None for 2-way markets
            away_odds = money_line.get("away")

        # Convert datetime to UTC-naive (remove timezone info)
        try:
            dt_temp = pd.to_datetime(start_iso)
            # If it has timezone, convert to UTC then remove timezone
            if hasattr(dt_temp, 'tz') and dt_temp.tz is not None:
                dt = dt_temp.tz_convert("UTC").tz_localize(None)
            else:
                # If no timezone, assume it's already UTC
                dt = dt_temp
        except Exception:
            dt = pd.NaT

        # Only add if we have essential data
        if home and away and home_odds is not None and away_odds is not None:
            rows.append({
                "league": league_name,
                "match_datetime_utc": dt,
                "home": home,
                "away": away,
                "home_odds": float(home_odds),
                "draw_odds": float(draw_odds) if draw_odds else None,
                "away_odds": float(away_odds),
                "source": "pinnacle",
            })

    return pd.DataFrame(rows)

def _normalize_spreads_to_df(items: List[Dict[str, Any]], league_code: str) -> pd.DataFrame:
    """
    Normalize Pinnacle API response to extract SPREAD data:
      league, match_datetime_utc, home, away, handicap, home_spread_odds, away_spread_odds, source="pinnacle"
    
    Pinnacle API structure for spreads:
    - events[].periods.num_0.spreads (object with handicap keys)
    - Each handicap has: {hdp, home, away, max}
    """
    rows = []
    for ev in items or []:
        # Extract team names
        home = ev.get("home")
        away = ev.get("away")
        
        # Extract datetime
        start_iso = ev.get("starts")
        
        # Extract league name
        league_name = ev.get("league_name", league_code)
        
        # Extract spreads from periods.num_0 (full match)
        periods = ev.get("periods", {})
        match_period = periods.get("num_0", {})
        spreads = match_period.get("spreads")
        
        # Convert datetime to UTC-naive
        try:
            dt_temp = pd.to_datetime(start_iso)
            if hasattr(dt_temp, 'tz') and dt_temp.tz is not None:
                dt = dt_temp.tz_convert("UTC").tz_localize(None)
            else:
                dt = dt_temp
        except Exception:
            dt = pd.NaT
        
        # Extract spread data - each handicap line is a separate bet
        if spreads and isinstance(spreads, dict) and home and away:
            for handicap_key, spread_data in spreads.items():
                try:
                    handicap = spread_data.get("hdp")
                    home_spread_odds = spread_data.get("home")
                    away_spread_odds = spread_data.get("away")
                    
                    # Only add if we have valid spread data
                    if handicap is not None and home_spread_odds and away_spread_odds:
                        rows.append({
                            "league": league_name,
                            "match_datetime_utc": dt,
                            "home": home,
                            "away": away,
                            "handicap": float(handicap),
                            "home_spread_odds": float(home_spread_odds),
                            "away_spread_odds": float(away_spread_odds),
                            "source": "pinnacle",
                        })
                except Exception:
                    continue
    
    return pd.DataFrame(rows)

def _fetch_league(session: requests.Session, league_code: str) -> pd.DataFrame:
    """
    Calls the Pinnacle API via RapidAPI to get market/odds data.
    Endpoint: /kit/v1/markets
    """
    # Map league
    meta = LEAGUE_MAP.get(league_code)
    if not meta:
        raise RuntimeError(f"No LEAGUE_MAP entry for code '{league_code}'. Add one in core/fetch_pinnacle.py")

    # Pinnacle API parameters
    params = {
        "event_type": "prematch",  # or "live" for live betting
        "sport_id": meta["sport_id"],  # Get sport_id from league map
        "is_have_odds": "true",
    }

    # Actual endpoint path from Pinnacle API
    path = "/kit/v1/markets"
    data = _get(session, path, params=params)

    # The API returns a dict with "events" array
    items = data.get("events", []) if isinstance(data, dict) else []
    return _normalize_to_df(items, league_code)

def load_soccer_league(league_code: str, save_raw: bool = True) -> pd.DataFrame:
    """
    Public entry called by compare_driver. Fetches odds from Pinnacle API.
    
    Args:
        league_code: League identifier (e.g., "EPL", "TENNIS", "HOCKEY", "BASKETBALL")
        save_raw: If True, saves the raw API response to sport-specific directory
    
    Returns:
        DataFrame with Pinnacle odds data
    
    Raises:
        RuntimeError: If API key is not set or API call fails
    """
    if not RAPIDAPI_KEY:
        raise RuntimeError("RAPIDAPI_KEY not set")

    root = Path(__file__).resolve().parents[1]
    
    # Determine sport-specific directory based on league code
    sport_map = {
        "EPL": "soccer",
        "SOCCER": "soccer",
        "TENNIS": "tennis",
        "HOCKEY": "hockey",
        "BASKETBALL": "basketball",
        "VOLLEYBALL": "volleyball",
        "FOOTBALL": "football",
        "NFL": "football",
    }
    sport_dir = sport_map.get(league_code, "other")
    raw_dir = root / "sports_data" / sport_dir
    raw_dir.mkdir(parents=True, exist_ok=True)

    with requests.Session() as s:
        df = _fetch_league(s, league_code)

    if df.empty:
        raise RuntimeError("RapidAPI returned 0 rows")

    # Save raw API data to CSV (overwrites existing file) in sport-specific folder
    if save_raw and not df.empty:
        raw_csv = raw_dir / f"pinnacle_{sport_dir}.csv"
        df.to_csv(raw_csv, index=False)
        print(f"[fetch_pinnacle] Saved raw data: {raw_csv.name}")

    print(f"[fetch_pinnacle] RapidAPI ok: {len(df)} rows")
    return df

def load_spreads(league_code: str, save_raw: bool = True) -> pd.DataFrame:
    """
    Fetch SPREAD odds from Pinnacle API for a specific sport.
    
    Args:
        league_code: Sport identifier (e.g., "BASKETBALL", "HOCKEY", "SOCCER")
        save_raw: If True, saves the raw spread data to sport-specific directory
    
    Returns:
        DataFrame with spread odds data (includes handicap, home_spread_odds, away_spread_odds)
    
    Raises:
        RuntimeError: If API key is not set or API call fails
    """
    if not RAPIDAPI_KEY:
        raise RuntimeError("RAPIDAPI_KEY not set")

    root = Path(__file__).resolve().parents[1]
    
    # Determine sport-specific directory
    sport_map = {
        "EPL": "soccer",
        "SOCCER": "soccer",
        "TENNIS": "tennis",
        "HOCKEY": "hockey",
        "BASKETBALL": "basketball",
        "VOLLEYBALL": "volleyball",
        "FOOTBALL": "football",
        "NFL": "football",
    }
    sport_dir = sport_map.get(league_code, "other")
    raw_dir = root / "sports_data" / sport_dir
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Fetch data using same endpoint as moneyline
    meta = LEAGUE_MAP.get(league_code)
    if not meta:
        raise RuntimeError(f"No LEAGUE_MAP entry for code '{league_code}'")
    
    params = {
        "event_type": "prematch",
        "sport_id": meta["sport_id"],
        "is_have_odds": "true",
    }
    
    path = "/kit/v1/markets"
    
    with requests.Session() as s:
        data = _get(s, path, params=params)
        items = data.get("events", []) if isinstance(data, dict) else []
        df = _normalize_spreads_to_df(items, league_code)

    if df.empty:
        print("[fetch_pinnacle] WARNING: No spread data returned")
        return pd.DataFrame()

    # Save raw spread data to CSV
    if save_raw and not df.empty:
        raw_csv = raw_dir / f"pinnacle_{sport_dir}_spreads.csv"
        df.to_csv(raw_csv, index=False)
        print(f"[fetch_pinnacle] Saved spread data: {raw_csv.name}")

    print(f"[fetch_pinnacle] Spreads ok: {len(df)} rows")
    return df
