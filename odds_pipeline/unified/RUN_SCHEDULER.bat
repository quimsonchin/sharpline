@echo off
title Automated Pipeline Scheduler - Every 5 Minutes
color 0A

echo.
echo ================================================================================
echo                    AUTOMATED PIPELINE SCHEDULER
echo ================================================================================
echo.
echo This will run the complete pipeline every 5 minutes continuously.
echo.
echo Features:
echo - Runs all MoJ scrapers (Soccer, Basketball, Hockey, Tennis, Football)
echo - Fetches Pinnacle odds for all sports
echo - Compares odds and calculates EV
echo - Updates all CSV files automatically
echo.
echo Press Ctrl+C to stop the scheduler at any time.
echo.
echo ================================================================================
echo.

cd /d "%~dp0"

echo Starting scheduler in 3 seconds...
timeout /t 3 /nobreak > nul

echo.
echo [%date% %time%] Launching automated scheduler...
echo.

python scheduler.py

echo.
echo [%date% %time%] Scheduler stopped.
echo.
pause
