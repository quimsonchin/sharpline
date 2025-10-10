# Raw Data Directory

This directory stores raw API responses from Pinnacle and MoJ APIs.

## Purpose

Saving raw API data provides several benefits:

1. **💰 Reduces API Costs** - Reuse data without making duplicate API calls
2. **📊 Historical Archive** - Track how odds change over time
3. **🔍 Audit Trail** - Know exactly what data was used for each comparison
4. **⚡ Faster Development** - Test with real data without hitting APIs
5. **🔄 Reproducibility** - Rerun comparisons with the exact same data

## File Naming Convention

Files are automatically named by league/sport (overwrites on each fetch):

```
pinnacle_{league_code}.csv
moj_{league_name}.csv
```

Examples:
- `pinnacle_epl.csv` - Latest Pinnacle data for EPL (overwrites on each fetch)
- `moj_premier_league.csv` - Latest MoJ data for Premier League (overwrites on each fetch)

## File Structure

### Pinnacle Raw Data
```csv
league,match_datetime_utc,home,away,home_odds,draw_odds,away_odds,source
EPL,2025-10-13 19:00:00,Liverpool,Chelsea,4.97,4.30,1.67,pinnacle
EPL,2025-10-14 15:00:00,Arsenal,Manchester United,2.10,3.40,3.80,pinnacle
```

### MoJ Raw Data
```csv
league,match_datetime_utc,home,away,home_odds,draw_odds,away_odds,source
Premier League,2025-10-13 19:00:00,Liverpool,Chelsea,4.50,4.20,2.00,moj
Premier League,2025-10-14 15:00:00,Arsenal,Manchester United,2.50,3.80,4.20,moj
```

## Usage

### Enable/Disable Raw Data Saving

By default, raw data is saved automatically. To disable:

```python
from core.fetch_pinnacle import load_soccer_league as pin_load
from core.fetch_moj import load_soccer_league as moj_load

# Disable raw data saving
pin = pin_load("EPL", save_raw=False)
moj = moj_load("Premier League", save_raw=False)
```

### Load from Saved Raw Data

To use previously saved raw data instead of making API calls:

```python
import pandas as pd

# Load latest raw data files
pin = pd.read_csv("data/raw/pinnacle_epl.csv")
moj = pd.read_csv("data/raw/moj_premier_league.csv")

# Use in comparison
from core.matcher import pair_rows
from core.ev import implied_probs_from_odds, no_vig_probs, ev_rate

pairs = pair_rows(pin, moj, min_score=90)
# ... continue with comparison logic
```

### Historical Data

Since files are overwritten on each fetch, if you need historical data:

**Option 1: Manual Backups**
```python
# Before running, backup current file
import shutil
from datetime import datetime

timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
shutil.copy(
    "data/raw/pinnacle_epl.csv",
    f"data/archive/pinnacle_epl_{timestamp}.csv"
)
```

**Option 2: External Version Control**
- Use git to track changes to CSV files
- Or save to a database with timestamps

## Storage Management

### Disk Space Considerations

- Each raw CSV file is typically 5-50 KB (for ~1000 matches)
- Files are overwritten on each fetch, so disk usage stays constant
- **No automatic cleanup needed** - files don't accumulate

### Manual Archiving (Optional)

If you want to keep historical snapshots:

**Create Archive Before Fetch:**
```powershell
# PowerShell script to backup before running
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$archiveDir = "data/archive"
New-Item -ItemType Directory -Force -Path $archiveDir | Out-Null

# Copy current files to archive
Copy-Item "data/raw/*.csv" -Destination "$archiveDir/backup_$timestamp/" -Recurse

# Now run your fetch
python compare_driver.py
```

## Best Practices

1. **Regular Cleanup** - Archive or delete old files monthly
2. **Version Control** - Don't commit raw data to git (already in .gitignore)
3. **Backup Important Data** - Keep copies of data used for significant decisions
4. **Document Changes** - If odds look unusual, save that raw data file separately

## Troubleshooting

### "No such file or directory: data/raw"
The directory is created automatically on first API call. If you see this error, create it manually:
```powershell
New-Item -ItemType Directory -Force -Path "odds_pipeline/data/raw"
```

### Files not being created
Check that `save_raw=True` is set (it's the default):
```python
df = load_soccer_league("EPL", save_raw=True)
```

### Permission errors
Ensure the application has write permissions to the `data/raw/` directory.

## Examples

### Daily Scheduled Fetch
```python
# fetch_daily.py
from core.fetch_pinnacle import load_soccer_league as pin_load
from core.fetch_moj import load_soccer_league as moj_load

# Fetch and save data for multiple leagues
leagues = [
    ("EPL", "Premier League"),
    ("LALIGA", "La Liga"),
    ("BUNDESLIGA", "Bundesliga"),
]

for pin_code, moj_name in leagues:
    print(f"Fetching {pin_code}...")
    pin = pin_load(pin_code, save_raw=True)
    moj = moj_load(moj_name, save_raw=True)
    print(f"  Pinnacle: {len(pin)} matches")
    print(f"  MoJ: {len(moj)} matches")
```

Schedule this script to run daily using Windows Task Scheduler or cron.

