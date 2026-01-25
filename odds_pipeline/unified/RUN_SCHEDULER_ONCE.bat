@echo off
title Test Pipeline Run - Single Execution
color 0B

echo.
echo ================================================================================
echo                        TEST PIPELINE RUN (SINGLE)
echo ================================================================================
echo.
echo This will run the pipeline once for testing purposes.
echo.
echo ================================================================================
echo.

cd /d "%~dp0"

echo [%date% %time%] Running pipeline once...
echo.

python scheduler.py --once

echo.
echo [%date% %time%] Single run completed.
echo.
pause
