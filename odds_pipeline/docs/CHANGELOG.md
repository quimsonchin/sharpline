# Changelog

## [1.4.0] - Simplified Raw Data Storage

### Changed
- **Raw CSV files now overwrite** instead of creating timestamped files
- `pinnacle_epl.csv` instead of `pinnacle_epl_20251010_143022.csv`
- Simpler file management - no accumulation of old files
- Updated RAW_DATA_README.md with new naming convention

### Benefits
- Cleaner `data/raw/` directory
- No disk space accumulation
- Easier to reference latest data
- Optional manual archiving if historical data needed

---

## [1.3.0] - API-Only Mode (Breaking Change)

### ⚠️ BREAKING CHANGES
- **Removed all fake/fallback CSV data**
- **APIs are now required** - system will not run without proper API configuration
- Both Pinnacle and MoJ APIs must be configured

### Removed
- `data/fake/pinnacle_epl.csv` - No longer using fake data
- `data/fake/moj_epl.csv` - No longer using fake data
- Fallback logic from `fetch_pinnacle.py`
- Fallback logic from `fetch_moj.py`

### Changed
- `load_soccer_league()` now raises `RuntimeError` if API is not configured
- No silent fallback to CSV - fails fast with clear error messages
- Production-only mode - always uses live API data

### Why This Change?
- Cleaner codebase
- No confusion between fake and real data
- Forces proper API setup
- More reliable for production use

---

## [1.2.0] - Code Cleanup & Production Ready

### Removed
- All test/development scripts (test_api.py, test_pinnacle_odds.py, test_markets.py, test_real_api.py)
- Legacy EV functions (remove_vig_1x2, ev_from_true_prob)
- Debug print statements
- Unnecessary code comments
- Python cache files

### Changed
- Streamlined fetch_pinnacle.py (removed verbose comments)
- Simplified error handling in fetch_moj.py
- Cleaned up compare_driver.py (removed sanity check prints)
- Production-ready codebase

---

## [1.1.0] - Raw Data Saving Feature

### Added
- Automatic API response archiving to `data/raw/` directory
- Timestamped CSV files for both Pinnacle and MoJ API responses
- `save_raw` parameter to enable/disable raw data saving (default: enabled)
- Complete documentation in `data/RAW_DATA_README.md`
- `.gitignore` file to exclude raw data from version control

### Changed
- `fetch_pinnacle.load_soccer_league()` now accepts `save_raw` parameter
- `fetch_moj.load_soccer_league()` now accepts `save_raw` parameter
- Updated README.md with raw data documentation

### Benefits
- Reduces API costs by allowing data reuse
- Creates historical archive for odds tracking
- Provides audit trail for all comparisons
- Enables faster testing with real data
- Allows reproducibility of analyses

---

## [1.0.0] - Initial Release

### Features
- ✅ Fetch odds from Pinnacle API (1000+ matches)
- ✅ Calculate no-vig probabilities from Pinnacle odds
- ✅ Compute expected value (EV) for MoJ bets
- ✅ Fuzzy matching of team names between sources
- ✅ Generate two CSV reports:
  - Full comparison of all matched games
  - Filtered report showing only profitable opportunities
- ✅ Automatic fallback to fake CSV data if APIs fail
- ✅ Customizable filtering criteria
- ✅ 3 decimal place precision for all numerical outputs
- ✅ Raw API data archiving with timestamps

### Core Modules
- `compare_driver.py` - Main comparison orchestrator
- `fetch_pinnacle.py` - Pinnacle API integration (RapidAPI)
- `fetch_moj.py` - MoJ API integration
- `matcher.py` - Team name fuzzy matching
- `ev.py` - EV calculation functions
- `normalize.py` - Data normalization utilities

### Documentation
- `README.md` - Complete project documentation
- `API_SETUP.md` - Detailed API configuration guide
- `QUICKSTART_API.md` - Quick start guide for API setup
- `RAW_DATA_README.md` - Raw data management guide
