@echo off
title Custom Interval Pipeline Scheduler
color 0E

echo.
echo ================================================================================
echo                    CUSTOM INTERVAL PIPELINE SCHEDULER
echo ================================================================================
echo.

cd /d "%~dp0"

set /p INTERVAL="Enter interval in minutes (default: 5): "
if "%INTERVAL%"=="" set INTERVAL=5

echo.
echo ================================================================================
echo.
echo Starting scheduler with %INTERVAL% minute intervals...
echo Press Ctrl+C to stop at any time.
echo.
echo ================================================================================
echo.

echo [%date% %time%] Launching scheduler with %INTERVAL% minute intervals...
echo.

python scheduler.py --interval %INTERVAL%

echo.
echo [%date% %time%] Scheduler stopped.
echo.
pause
