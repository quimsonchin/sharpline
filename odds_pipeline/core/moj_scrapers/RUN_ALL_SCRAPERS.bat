@echo off
echo ============================================================
echo Running All MoJ Scrapers (Soccer, Basketball, Hockey, Tennis)
echo ============================================================
echo.

cd /d "%~dp0"
python run_all_scrapers.py

echo.
echo ============================================================
echo Script finished. Press any key to exit...
pause >nul

