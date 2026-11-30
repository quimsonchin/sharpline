# one place for folder paths so moving files around doesnt break stuff
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"          # all the csv output goes here
CACHE_DIR = DATA_DIR / "cache"    # scraper cookies + league lists


def sport_dir(sport: str) -> Path:
    """data/<sport>/, created if it doesnt exist yet"""
    d = DATA_DIR / sport
    d.mkdir(parents=True, exist_ok=True)
    return d
