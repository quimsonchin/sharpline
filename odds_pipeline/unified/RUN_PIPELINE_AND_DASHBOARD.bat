@echo off
color 0A
title Sports Odds Pipeline
cls

echo.
echo  ===============================================
echo     SPORTS ODDS - AUTO REFRESHING DASHBOARD
echo  ===============================================
echo.
echo  Sports: Soccer, Basketball, Hockey, Tennis, Football
echo  Sources: MoJ vs Pinnacle Odds Comparison
echo  Refresh: Every 15 minutes automatically
echo.
echo  Initial run: ~6-7 minutes
echo.
echo  Press any key to start...
pause >nul
cls

cd /d "%~dp0.."

REM Run the pipeline first with full output
echo.
echo  ===============================================
echo  STEP 1/3: RUNNING PIPELINE
echo  ===============================================
echo.
echo  Scraping MoJ data...
echo  Fetching Pinnacle odds...
echo  Calculating EV and comparisons...
echo.
python -u unified/run_all_pipeline.py

REM Capture the error level immediately
set PIPELINE_ERROR=%ERRORLEVEL%
echo.
echo  Pipeline exit code: %PIPELINE_ERROR%
echo.

REM Check if pipeline succeeded
if %PIPELINE_ERROR% NEQ 0 (
    echo.
    echo  ===============================================
    echo  PIPELINE FAILED
    echo  ===============================================
    echo.
    echo  Error code: %PIPELINE_ERROR%
    echo  Dashboard will NOT be launched.
    echo.
    echo  Press any key to close...
    pause >nul
    exit /b 1
)

echo  ===============================================
echo  PIPELINE COMPLETED
echo  ===============================================

REM Launch the dashboard with auto-refresh
echo.
echo  ===============================================
echo  STEP 2/3: LAUNCHING DASHBOARD
echo  ===============================================
echo.
echo  Opening dashboard in browser...
echo  Auto-refresh: Every 15 minutes
echo  Keep this window open
echo  Press Ctrl+C to stop
echo.
echo  Starting in 3 seconds...
timeout /t 3 /nobreak >nul

echo.
echo  Launching dashboard...
start "Dashboard" cmd /c "python -m streamlit run unified/dashboard_master.py"

REM Start auto-refresh scheduler in background
echo.
echo  ===============================================
echo  STEP 3/3: AUTO-REFRESH ACTIVE
echo  ===============================================
echo.
echo  Auto-refresh scheduler running
echo  Pipeline runs every 15 minutes
echo  Dashboard open in separate window
echo.
echo  Press Ctrl+C to stop everything
echo.

:LOOP
echo.
echo  [%date% %time%] Starting pipeline run...
python unified/scheduler.py --interval 15 --once
echo  [%date% %time%] Pipeline completed - Waiting 15 minutes...
timeout /t 900 /nobreak >nul
goto LOOP