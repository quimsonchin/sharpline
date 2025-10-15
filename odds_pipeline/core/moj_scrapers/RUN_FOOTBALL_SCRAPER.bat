@echo off
REM Football Scraper Launcher
echo ================================================
echo   MoJ Football Scraper
echo ================================================
echo.

cd /d "%~dp0..\.."

echo Running Football scraper...
echo This will:
echo   1. Discover all available football leagues
echo   2. Scrape odds from all leagues
echo   3. Save to sports_data/football/moj_all_leagues.csv
echo.
echo This may take a few minutes...
echo.

python core/moj_scrapers/fetch_moj_football.py --all

echo.
echo ================================================
echo   Football scraping complete!
echo ================================================
echo.

pause

