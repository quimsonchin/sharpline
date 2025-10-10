import unicodedata, re, pandas as pd

def clean_team(s:str)->str:
    s = unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode()
    s = re.sub(r'\b(FC|CF|AC|SC|U\d{2}|II)\b','', s, flags=re.I)
    s = re.sub(r'\s+',' ', s).strip().lower()
    return s

def to_utc(dt_series, tz_local="America/Toronto"):
    return (pd.to_datetime(dt_series)
            .dt.tz_localize(tz_local)
            .dt.tz_convert("UTC")
            .dt.tz_localize(None))
