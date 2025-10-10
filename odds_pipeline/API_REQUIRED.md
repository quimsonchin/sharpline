# ⚠️ API Configuration Required

## This System Now Requires API Access

As of version 1.3.0, **both APIs must be configured** before the system can run.

---

## ✅ Pinnacle API - Already Configured

Your Pinnacle API is working perfectly:
- ✅ API Key: Configured in `core/fetch_pinnacle.py`
- ✅ Fetching: 1000+ soccer matches
- ✅ Status: **OPERATIONAL**

---

## ❌ MoJ API - Configuration Needed

The MoJ API must be configured before you can run comparisons.

### Option 1: Environment Variables (Recommended)

**PowerShell:**
```powershell
$env:MOJ_API_URL="https://api.moj.com"
$env:MOJ_API_KEY="your_api_key_here"
```

**Linux/Mac:**
```bash
export MOJ_API_URL="https://api.moj.com"
export MOJ_API_KEY="your_api_key_here"
```

### Option 2: Update `fetch_moj.py` Directly

Edit `core/fetch_moj.py`:
```python
MOJ_API_URL = "https://api.moj.com"
MOJ_API_KEY = "your_api_key_here"
```

---

## Error Message

If you try to run without configuring MoJ:

```
RuntimeError: MOJ_API_URL not configured. Set MOJ_API_URL environment variable.
```

**Solution:** Configure the MoJ API using one of the options above.

---

## Why No Fallback Data?

**Previous Version:**
- ❌ Used fake CSV data when API failed
- ❌ Mixed real and fake data
- ❌ Confusing for production use

**Current Version:**
- ✅ Production-ready
- ✅ Always uses real API data
- ✅ Fails fast with clear error messages
- ✅ No confusion about data sources

---

## Next Steps

1. **Get MoJ API Access**
   - Contact MoJ for API credentials
   - Or find an alternative sportsbook with an API

2. **Configure MoJ API**
   - Set environment variables
   - Or update `core/fetch_moj.py`

3. **Run the System**
   ```powershell
   cd odds_pipeline
   python compare_driver.py
   ```

4. **Verify Success**
   ```
   [fetch_pinnacle] RapidAPI ok: 1024 rows
   [fetch_moj] API ok: 150 rows
   Wrote ...comparison_soccer_moneyline.csv with 25 rows.
   ```

---

## For Testing/Development

If you need to test the system before getting MoJ API access:

1. **Use Saved Pinnacle Data**
   - Check `data/raw/pinnacle_epl_*.csv` for real match data

2. **Create Test MoJ Data**
   - Copy some matches from Pinnacle CSV
   - Adjust odds slightly
   - Save as a CSV for testing

3. **Temporarily Modify Code**
   - Add a test data loader
   - Remove after testing

**But for production use, APIs are required.**

---

## Need Help?

See:
- **API_SETUP.md** - Detailed API configuration
- **QUICKSTART_API.md** - Quick start guide
- **README.md** - Main documentation

