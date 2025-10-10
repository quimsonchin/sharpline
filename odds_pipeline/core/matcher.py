import pandas as pd
from rapidfuzz import fuzz
from core.normalize import clean_team

def pair_rows(pin_df, moj_df, min_score=90, time_tol_hours=36):
    out = []
    for i, pr in pin_df.iterrows():
        best = None
        for j, mr in moj_df.iterrows():
            s1 = fuzz.token_set_ratio(clean_team(pr["home"]), clean_team(mr["home"]))
            s2 = fuzz.token_set_ratio(clean_team(pr["away"]), clean_team(mr["away"]))
            s3 = fuzz.token_set_ratio(clean_team(pr["home"]), clean_team(mr["away"]))
            s4 = fuzz.token_set_ratio(clean_team(pr["away"]), clean_team(mr["home"]))
            score = max((s1+s2)/2, (s3+s4)/2)
            # Ensure both datetimes are timezone-naive for comparison
            dt_pin = pd.to_datetime(pr["match_datetime_utc"]).tz_localize(None) if hasattr(pd.to_datetime(pr["match_datetime_utc"]), 'tz') and pd.to_datetime(pr["match_datetime_utc"]).tz else pd.to_datetime(pr["match_datetime_utc"])
            dt_moj = pd.to_datetime(mr["match_datetime_utc"]).tz_localize(None) if hasattr(pd.to_datetime(mr["match_datetime_utc"]), 'tz') and pd.to_datetime(mr["match_datetime_utc"]).tz else pd.to_datetime(mr["match_datetime_utc"])
            time_ok = abs((dt_pin - dt_moj).total_seconds()) <= time_tol_hours*3600
            if time_ok and score >= min_score:
                if best is None or score > best[0]:
                    best = (score, i, j)
        if best:
            out.append((best[1], best[2], int(best[0])))
    return out
