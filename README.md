# SportingOddsComp

A sports betting odds comparison tool that identifies positive expected value (EV) betting opportunities by comparing odds from Pinnacle (sharp market) with MoJ odds.

## 🎯 What It Does

1. **Fetches odds** from Pinnacle and MoJ for soccer matches
2. **Calculates no-vig (true) probabilities** from Pinnacle odds
3. **Computes expected value (EV)** for MoJ bets
4. **Identifies profitable opportunities** based on customizable criteria
5. **Outputs CSV reports** for analysis and action

## 📁 Project Structure

```
SportingOddsComp/
├── odds_pipeline/
│   ├── compare_driver.py          # Main script - runs the comparison
│   ├── core/
│   │   ├── fetch_pinnacle.py      # Fetch Pinnacle odds (API + fallback)
│   │   ├── fetch_moj.py           # Fetch MoJ odds (API + fallback)
│   │   ├── matcher.py             # Match games between sources
│   │   ├── normalize.py           # Data normalization utilities
│   │   └── ev.py                  # EV calculation functions
│   ├── data/
│   │   ├── fake/                  # Sample/fallback data
│   │   ├── raw/                   # Saved API responses (with timestamps)
│   │   └── RAW_DATA_README.md     # Raw data documentation
│   ├── output/soccer/             # Generated CSV reports
│   └── docs/                      # Documentation
│       ├── API_SETUP.md
│       ├── QUICKSTART_API.md
│       ├── CHANGELOG.md
│       ├── API_REQUIRED.md
│       ├── PROJECT_SUMMARY.md
│       ├── RAW_DATA_README.md
│       └── schema.md
└── README.md                       # This file
```

## 🚀 Quick Start

### 1. Install Dependencies

```powershell
pip install pandas requests rapidfuzz
# Optional: pip install python-dotenv  # for .env file support
```

### 2. Configure APIs (Required)

⚠️ **Both APIs must be configured before running the system.**

**Pinnacle API** (Already configured):
```python
# In core/fetch_pinnacle.py
RAPIDAPI_KEY = "your_api_key_here"  # Already set
```

**MoJ API** (Needs configuration):
```python
# Set environment variable
$env:MOJ_API_URL="https://api.moj.com"
$env:MOJ_API_KEY="your_moj_api_key"
```

### 3. Run the Comparison

```powershell
cd odds_pipeline
python compare_driver.py
```

This will generate two reports in `output/soccer/`:
- `comparison_soccer_moneyline.csv` - All matched games
- `comparison_soccer_moneyline_filtered.csv` - Only profitable opportunities

See **[API_SETUP.md](odds_pipeline/docs/API_SETUP.md)** for detailed instructions on:
- Setting up Pinnacle API (RapidAPI)
- Setting up MoJ API
- Configuring environment variables
- Testing API connections

## 📊 Output Files

### comparison_soccer_moneyline.csv (Full Report)

All matched games with complete data:

| Column | Description |
|--------|-------------|
| `league` | League name |
| `match_datetime_utc` | Match start time (UTC) |
| `home` / `away` | Team names |
| `pin_home_odds` / `pin_away_odds` / `pin_draw_odds` | Pinnacle odds (decimal) |
| `pin_home_prob_nv` / `pin_away_prob_nv` / `pin_draw_prob_nv` | No-vig probabilities from Pinnacle |
| `moj_home_odds` / `moj_away_odds` / `moj_draw_odds` | MoJ odds (decimal) |
| `ev_home` / `ev_away` / `ev_draw` | Expected value per $1 bet |
| `ev_home_per_100` / `ev_away_per_100` / `ev_draw_per_100` | Expected value per $100 bet |
| `match_quality` | Fuzzy match score (0-100) |

### comparison_soccer_moneyline_filtered.csv (Action Report)

Only bets meeting all criteria:
- ✅ MoJ odds ≤ 5.0
- ✅ Delta (MoJ - Pinnacle) ≥ 0.30
- ✅ EV > 0
- ✅ Match quality ≥ 90

Additional columns:
- `delta_home` / `delta_away` / `delta_draw` - Odds difference (MoJ - Pinnacle)

## 🔧 Configuration

### Filtering Criteria

Edit `compare_driver.py` to adjust the filtering rules (line ~110):

```python
def keep_side(odds_moj, delta, ev):
    return float(odds_moj) <= 5.0 and float(delta) >= 0.30 and float(ev) > 0
```

### Decimal Precision

All numerical outputs are rounded to 3 decimal places by default (line ~88):

```python
df[col] = df[col].round(3)
```

### League Mappings

Update league codes in:
- `core/fetch_pinnacle.py` - Line ~20
- `core/fetch_moj.py` - Line ~18

## 📈 Understanding the Math

### No-Vig Probability Calculation

1. **Implied Probability** = 1 / Pinnacle Odds
2. **Total Implied Probability** = Sum of all implied probabilities
3. **No-Vig (True) Probability** = Implied Probability / Total Implied Probability

### Expected Value Calculation

```
EV per $100 = (True Win % × Amount Won) - (Loss % × 100)
            = (p_win × (100 × (odds - 1))) - ((1 - p_win) × 100)

EV rate = EV per $100 / 100
```

Positive EV = Profitable bet over the long run

## 🎮 Example Usage

### Run for Specific League

```python
from compare_driver import compare_soccer

# Compare English Premier League
df = compare_soccer("EPL", "Premier League")

# Compare La Liga
df = compare_soccer("LALIGA", "La Liga")
```

### Access DataFrame in Code

```python
import pandas as pd

# Read generated reports
full_df = pd.read_csv("output/soccer/comparison_soccer_moneyline.csv")
filtered_df = pd.read_csv("output/soccer/comparison_soccer_moneyline_filtered.csv")

# Find best EV bets
best_bets = filtered_df.nlargest(10, 'ev_home_per_100')
print(best_bets[['home', 'away', 'moj_home_odds', 'ev_home_per_100', 'delta_home']])
```

## 🔍 Testing

### Test Pinnacle Fetcher
```powershell
python -c "from core.fetch_pinnacle import load_soccer_league; print(load_soccer_league('EPL'))"
```

### Test MoJ Fetcher
```powershell
python -c "from core.fetch_moj import load_soccer_league; print(load_soccer_league('Premier League'))"
```

### Test Match Quality
```powershell
python -c "from core.matcher import fuzzy_match; print(fuzzy_match('Manchester United', 'Manchester Utd'))"
```

## 🛠️ Troubleshooting

### "FileNotFoundError: No such file or directory"
- Run from the `odds_pipeline` directory
- Or use full paths in your Python commands

### "RAPIDAPI_KEY not set"
- See [API_SETUP.md](odds_pipeline/API_SETUP.md) for configuration
- APIs will auto-fallback to CSV data if not configured

### "can't encode character" (Unicode Error)
- This is fixed in the latest version
- If you see it, ensure you're using UTF-8 encoding

### Empty Filtered CSV
- Normal if no bets meet criteria
- Adjust filtering rules or check sample data

## 💾 Raw Data Saving

### Automatic API Response Archiving

When APIs are successfully called, raw responses are automatically saved to `data/raw/` (overwrites on each fetch):

```
pinnacle_epl.csv
moj_premier_league.csv
```

**Benefits:**
- 💰 Reduces API calls (save money)
- 📊 Historical data tracking
- 🔍 Complete audit trail
- ⚡ Faster testing with real data

**Disable if needed:**
```python
pin = pin_load("EPL", save_raw=False)
moj = moj_load("Premier League", save_raw=False)
```

See **[RAW_DATA_README.md](odds_pipeline/docs/RAW_DATA_README.md)** for:
- Storage management
- Cleanup scripts
- Loading saved data
- Historical analysis

## 📝 Next Steps

1. ✅ **Set up APIs** - Follow [API_SETUP.md](odds_pipeline/API_SETUP.md)
2. ✅ **Configure leagues** - Add your preferred leagues to the LEAGUE_MAP
3. ✅ **Adjust filters** - Customize criteria for your betting strategy
4. ✅ **Manage raw data** - Set up cleanup/archiving (see RAW_DATA_README.md)
5. ✅ **Automate** - Set up scheduled runs (cron/Task Scheduler)
6. ✅ **Integrate** - Build alerts, notifications, or auto-betting

## ⚠️ Disclaimer

This tool is for educational and analytical purposes only. Sports betting involves risk. Always gamble responsibly and within your means. Past performance does not guarantee future results.

## 📄 License

MIT License - See LICENSE file for details

## 🤝 Contributing

Issues and pull requests welcome!
