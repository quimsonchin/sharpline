@echo off
color 0A
title Master Pipeline + Dashboard
echo ========================================================
echo   MASTER PIPELINE + DASHBOARD - ALL SPORTS
echo ========================================================
echo.
echo This will:
echo 1. Run all MoJ scrapers (Soccer, Basketball, Hockey, Tennis)
echo 2. Fetch Pinnacle data and run comparisons
echo 3. Launch the Master Dashboard
echo.
echo Estimated time: 10-15 minutes
echo.
echo All output will be shown below in real-time...
echo ========================================================
echo.
echo Press any key to start...
pause >nul

cd /d "%~dp0.."

REM Run the pipeline first with full output
echo.
echo ========================================================
echo [STEP 1/2] RUNNING MASTER PIPELINE
echo ========================================================
echo.
python -u unified/run_all_pipeline.py

REM Capture the error level immediately
set PIPELINE_ERROR=%ERRORLEVEL%
echo.
echo Pipeline exit code: %PIPELINE_ERROR%
echo.

REM Check if pipeline succeeded
if %PIPELINE_ERROR% NEQ 0 (
    echo.
    echo ========================================================
    echo ERROR: Pipeline failed with exit code %PIPELINE_ERROR%
    echo Dashboard will NOT be launched.
    echo ========================================================
    echo.
    echo Press any key to close...
    pause >nul
    exit /b 1
)

REM Launch the dashboard
echo.
echo ========================================================
echo [STEP 2/2] LAUNCHING MASTER DASHBOARD
echo ========================================================
echo.
echo Pipeline completed successfully!
echo Opening Master Dashboard in your browser...
echo.
echo NOTE: The dashboard will open in a new browser tab.
echo Keep this window open while using the dashboard.
echo Press Ctrl+C in this window to stop the dashboard.
echo ========================================================
echo.
echo Starting dashboard in 3 seconds...
timeout /t 3 /nobreak

echo.
echo Launching Streamlit...
echo.
python -m streamlit run unified/dashboard_master.py

REM If streamlit exits, pause before closing
echo.
echo Dashboard closed.
pause

