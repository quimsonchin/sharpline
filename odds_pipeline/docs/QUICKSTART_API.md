# Quick Start: Getting the API Working

## 🎯 Goal
Get real odds data from RapidAPI instead of using fake CSV files.

## ✅ What You Need
- [x] RapidAPI account (you have this)
- [x] API Key (you have this: `b66793...`)
- [ ] Subscription to a sports odds API
- [ ] Correct endpoint configuration

---

## 📋 Step-by-Step Instructions

### STEP 1: Find Out Which API You're Subscribed To

1. Go to **[RapidAPI.com](https://rapidapi.com/)**
2. Click **"My Apps"** or **"Dashboard"** in the top right
3. Click **"Subscriptions"** or **"My Subscriptions"**
4. Look for sports/odds APIs you're subscribed to

**Common sports odds APIs:**
- The Odds API
- API-Football
- Live Sports Odds
- SportsData.io

---

### STEP 2: Test Your API Connection

Run the test script I created:

```powershell
cd odds_pipeline
python test_api.py
```

This will test 4 common APIs. Look for **"✅ SUCCESS!"**

If one succeeds, it will save the response to `api_test_response.json`.

---

### STEP 3: Update the Code

Once you find which API works, update `core/fetch_pinnacle.py`:

#### Example: If "The Odds API" works

```python
# Line 16 - Update the host
RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST", "odds.p.rapidapi.com")

# Line 123 - Update the endpoint path
path = "/v4/sports/soccer_epl/odds"

# Lines 112-119 - Update the parameters
params = {
    "regions": "us",
    "markets": "h2h",
    "oddsFormat": "decimal",
}
```

#### Example: If "API-Football" works

```python
# Line 16 - Update the host
RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST", "api-football-v1.p.rapidapi.com")

# Line 123 - Update the endpoint path
path = "/v3/odds"

# Lines 112-119 - Update the parameters
params = {
    "league": "39",  # 39 = Premier League
    "season": "2024",
    "bookmaker": "8",  # Pinnacle's ID
}
```

---

### STEP 4: Update Field Mappings

After the API call succeeds, check `api_test_response.json` to see the response structure.

Update `_normalize_to_df()` in `fetch_pinnacle.py` (lines 40-95) to match the field names:

```python
# Example for The Odds API
home = ev.get("home_team")
away = ev.get("away_team")
start_iso = ev.get("commence_time")

# Example for API-Football
home = ev["teams"]["home"]["name"]
away = ev["teams"]["away"]["name"]
start_iso = ev["fixture"]["date"]
```

---

### STEP 5: Test the Full Pipeline

```powershell
cd odds_pipeline
python compare_driver.py
```

Look for:
```
✅ [fetch_pinnacle] RapidAPI ok: 15 rows
✅ [fetch_pinnacle] Saved raw data: pinnacle_epl_20251010_143022.csv
```

---

## 🔍 Troubleshooting

### "404 Not Found"
- Wrong endpoint path or host
- Run `test_api.py` to find the correct one

### "401 Unauthorized" / "403 Forbidden"
- API key is wrong
- Or you're not subscribed to this API
- Check your RapidAPI subscriptions

### "429 Too Many Requests"
- You've hit the rate limit
- Wait a few minutes
- Upgrade your API plan if needed

### "RapidAPI returned 0 rows"
- API is working but returned no data
- Check if the league/sport parameters are correct
- Try different league IDs or names

---

## 📚 Alternative: Use a Different API

If you don't have access to Pinnacle odds specifically, you can use ANY odds API and compare them:

### Option 1: Compare Two Different Bookmakers
```python
# fetch_pinnacle.py - Use Bet365 odds
# fetch_moj.py - Use DraftKings odds
```

### Option 2: Use Free APIs

**The Odds API** (free tier available):
- Website: https://the-odds-api.com/
- RapidAPI: Search for "The Odds API"
- Free tier: 500 requests/month

**API-Football** (free tier available):
- RapidAPI: Search for "API-Football"
- Includes odds data
- Free tier: 100 requests/day

---

## ✨ Quick Win: Just Want It Working?

If you just want to see it work with real data:

1. **Subscribe to "The Odds API" on RapidAPI** (has free tier)
2. **Run the test script:**
   ```powershell
   python test_api.py
   ```
3. **If Test 1 succeeds**, update `fetch_pinnacle.py` line 16:
   ```python
   RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST", "odds.p.rapidapi.com")
   ```
4. **Run the comparison:**
   ```powershell
   python compare_driver.py
   ```

---

## 📞 Need More Help?

1. Check the API's documentation page on RapidAPI
2. Look at the "Code Snippets" section for Python examples
3. Use `test_api.py` to experiment with different endpoints
4. Check `api_test_response.json` to see the actual data structure

**The key is:**
- Find an API you have access to
- Update the host, endpoint, and parameters to match that API
- Update the field mappings to match the response structure

Good luck! 🚀

