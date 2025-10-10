# Raw
pinnacle_<league>_moneyline.csv:
  league, match_datetime_utc, home, away, home_odds, draw_odds, away_odds, source

moj_<league>_moneyline.csv:
  league, match_datetime_local, home, away, home_odds, draw_odds, away_odds, source

# Output
comparison_soccer_moneyline.csv:
  league, match_datetime_utc, home, away,
  pin_home_odds, pin_draw_odds, pin_away_odds,
  pin_home_prob_nv, pin_draw_prob_nv, pin_away_prob_nv,
  moj_home_odds, moj_draw_odds, moj_away_odds,
  ev_home, ev_draw, ev_away,
  match_quality, notes
