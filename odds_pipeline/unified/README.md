# Master Sports Dashboard

## Quick Start

**Double-click this file:**
```
RUN_PIPELINE_AND_DASHBOARD.bat
```

This will:
1. Run all scrapers (Soccer, Basketball, Hockey, Tennis)
2. Fetch Pinnacle data
3. Launch the Master Dashboard

Takes ~10-15 minutes, then dashboard opens automatically.

## What You Get

**Master Dashboard** shows all sports in one unified view:
- ⚽ Soccer
- 🏀 Basketball  
- 🏒 Hockey
- 🎾 Tennis

## Inside the Dashboard

- **"Refresh View"** button - Reload current data
- **"Run Pipeline"** button - Get fresh data from all sources
- **Global filters** - EV %, Match Quality
- **Toggle sports** on/off

## Individual Sport Dashboards (For Debugging)

Located in `../dashboards/`:
- `run_soccer_dashboard.bat`
- `run_basketball_dashboard.bat`
- `run_hockey_dashboard.bat`
- `run_tennis_dashboard.bat`

## Files in This Folder

- **`RUN_PIPELINE_AND_DASHBOARD.bat`** - Main launcher (use this)
- **`run_all_pipeline.py`** - Pipeline script
- **`dashboard_master.py`** - Master dashboard code
- **`README.md`** - This file

That's it! 🎉

