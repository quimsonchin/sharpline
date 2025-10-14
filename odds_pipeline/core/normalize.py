import unicodedata, re, pandas as pd

# Team name aliases - maps alternative names to canonical names
# This helps match teams across different data sources (MoJ vs Pinnacle)
TEAM_ALIASES = {
    # Basketball - EuroLeague
    "emporio armani milan": "olimpia milano",
    "ea7 milano": "olimpia milano",
    "armani milano": "olimpia milano",
    "emporio armani": "olimpia milano",
    "asvel lyon-villeurbanne": "asvel villeurbanne",
    "asvel lyon villeurbanne": "asvel villeurbanne",
    "saski baskonia": "baskonia vitoria gasteiz",
    "baskonia": "baskonia vitoria gasteiz",
    "paris basketball": "paris",
    "partizan belgrade": "kk partizan belgrade",
    "partizan": "kk partizan belgrade",
    "hapoel tel aviv": "hapoel tel-aviv",
    "panathinaikos": "panathinaikos bc",
    "valencia": "valencia bc",
    "as monaco": "monaco",
    
    # Hockey - NHL (team name shortcuts)
    "new york-r": "new york rangers",
    "montreal": "montreal canadiens",
    "montréal": "montreal canadiens",
    "tampa bay": "tampa bay lightning",
    "caroline": "carolina hurricanes",
    "carolina": "carolina hurricanes",
    
    # Soccer - common variations
    "d.c.": "d.c. united",
    "dc united": "d.c. united",
    "montr�al": "montreal",
    
    # Tennis - player name variations
    "ye-xin ma": "yexin ma",
    "jaqueline cristian": "jaqueline adina cristian",
    "gilles arnaud bailly": "gilles-arnaud bailly",
    
    # Add more aliases as needed for other sports/leagues
}

def normalize_team_name(team_name: str) -> str:
    """
    Normalize team name using aliases and cleaning.
    This helps match teams across different data sources.
    
    Args:
        team_name: Original team name
    
    Returns:
        Normalized team name
    """
    if not team_name or pd.isna(team_name):
        return ""
    
    # First apply basic cleaning
    cleaned = clean_team(team_name)
    
    # Then check if there's a known alias
    if cleaned in TEAM_ALIASES:
        return TEAM_ALIASES[cleaned]
    
    return cleaned

def clean_team(s:str)->str:
    """
    Basic team name cleaning - removes accents, common prefixes, extra spaces.
    """
    s = unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode()
    s = re.sub(r'\b(FC|CF|AC|SC|U\d{2}|II)\b','', s, flags=re.I)
    s = re.sub(r'\s+',' ', s).strip().lower()
    return s

def to_utc(dt_series, tz_local="America/Toronto"):
    return (pd.to_datetime(dt_series)
            .dt.tz_localize(tz_local)
            .dt.tz_convert("UTC")
            .dt.tz_localize(None))
