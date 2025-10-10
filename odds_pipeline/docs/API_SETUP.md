# API Setup Guide

This guide explains how to configure the odds fetchers to use real APIs instead of fake CSV data.

## Overview

The system can fetch odds from:
- **Pinnacle** (via RapidAPI)
- **MoJ** (via their API or web scraping)

Both fetchers will **automatically fall back to CSV data** if the API fails or is not configured.

---

## 1. Pinnacle API Setup (RapidAPI)

### Step 1: Get RapidAPI Access

1. Go to [RapidAPI.com](https://rapidapi.com/)
2. Sign up for a free account
3. Search for "Pinnacle odds" or "sports odds" APIs
4. Subscribe to an API that provides Pinnacle odds data
5. Copy your **API Key** from the dashboard

### Step 2: Set Environment Variables

**Windows PowerShell:**
```powershell
$env:RAPIDAPI_KEY="your_api_key_here"
$env:RAPIDAPI_HOST="pinnacle-odds.p.rapidapi.com"  # Use the host from your API docs
```

**Windows CMD:**
```cmd
set RAPIDAPI_KEY=your_api_key_here
set RAPIDAPI_HOST=pinnacle-odds.p.rapidapi.com
```

**Linux/Mac:**
```bash
export RAPIDAPI_KEY="your_api_key_here"
export RAPIDAPI_HOST="pinnacle-odds.p.rapidapi.com"
```

### Step 3: Update League Mappings

Edit `core/fetch_pinnacle.py` and update the `LEAGUE_MAP`:

```python
LEAGUE_MAP = {
    "EPL": {"sport": "soccer", "league": "England Premier League"},
    "LALIGA": {"sport": "soccer", "league": "Spain La Liga"},
    "BUNDESLIGA": {"sport": "soccer", "league": "Germany Bundesliga"},
    # Add more leagues as needed
}
```

### Step 4: Adjust API Endpoint

Check your RapidAPI documentation for the correct endpoint path and parameters. Update in `core/fetch_pinnacle.py`:

```python
# Line ~123
path = "/odds"  # Update to match your API's endpoint

# Line ~112-119
params = {
    "bookmaker": "Pinnacle",
    "sport": meta["sport"],
    "league": meta["league"],
    "oddsFormat": "DECIMAL",
    "market": "moneyline",
    "scope": "prematch",
}
```

---

## 2. MoJ API Setup

### Step 1: Get API Access

- Contact MoJ to get API access credentials
- Or determine if you need to use web scraping instead

### Step 2: Set Environment Variables

**Windows PowerShell:**
```powershell
$env:MOJ_API_URL="https://api.moj.com"  # Replace with actual URL
$env:MOJ_API_KEY="your_moj_api_key"     # If required
```

### Step 3: Update League Mappings

Edit `core/fetch_moj.py` and update the `LEAGUE_MAP`:

```python
LEAGUE_MAP = {
    "Premier League": {"id": "premier-league", "sport": "soccer"},
    "La Liga": {"id": "la-liga", "sport": "soccer"},
    # Add more leagues
}
```

### Step 4: Adjust API Response Parsing

After making your first API call, check the response structure and update `_normalize_to_df()` in `core/fetch_moj.py` to match the actual field names.

---

## 3. Testing the APIs

### Test Pinnacle API:
```powershell
cd odds_pipeline
python -c "from core.fetch_pinnacle import load_soccer_league; df = load_soccer_league('EPL'); print(df)"
```

### Test MoJ API:
```powershell
cd odds_pipeline
python -c "from core.fetch_moj import load_soccer_league; df = load_soccer_league('Premier League'); print(df)"
```

### Test Full Pipeline:
```powershell
cd odds_pipeline
python compare_driver.py
```

---

## 4. Common Issues

### "RAPIDAPI_KEY not set"
- Make sure you've set the environment variable in your current shell session
- Environment variables are only available in the session where they're set
- Consider creating a `.env` file and using `python-dotenv` package

### "RapidAPI returned 0 rows"
- Check that the league name/code is correct
- Verify the API endpoint path and parameters
- Check your API subscription limits

### API Falls Back to CSV
- This is normal if APIs aren't configured
- Check console output for error messages
- Verify your API credentials and URLs

---

## 5. Using .env File (Recommended)

Instead of setting environment variables each time, create a `.env` file:

### Install python-dotenv:
```powershell
pip install python-dotenv
```

### Create `.env` file in project root:
```env
# Pinnacle API (RapidAPI)
RAPIDAPI_KEY=your_rapid_api_key_here
RAPIDAPI_HOST=pinnacle-odds.p.rapidapi.com

# MoJ API
MOJ_API_URL=https://api.moj.com
MOJ_API_KEY=your_moj_api_key

# Timezone for local times
TZ_LOCAL=America/Toronto
```

### Update fetch files to load .env:

Add this at the top of `core/fetch_pinnacle.py` and `core/fetch_moj.py`:

```python
from dotenv import load_dotenv
load_dotenv()  # This loads the .env file
```

---

## 6. Alternative: Web Scraping

If MoJ doesn't have an API, you can implement web scraping. Create `core/scrape_moj.py`:

```python
import requests
from bs4 import BeautifulSoup
import pandas as pd

def scrape_moj_odds(league_name: str) -> pd.DataFrame:
    # Your web scraping logic here
    pass
```

Then update `fetch_moj.py` to use the scraper as a fallback.

---

## Support

For issues or questions:
1. Check the API documentation from your provider
2. Test API calls using Postman or curl first
3. Enable debug logging to see actual API responses

