@echo off
echo ==========================================
echo  Soccer Betting Dashboard Launcher
echo ==========================================
echo.
echo Checking for Streamlit...
python -c "import streamlit" 2>nul
if errorlevel 1 (
    echo ERROR: Streamlit is not installed!
    echo.
    echo Installing Streamlit now...
    pip install streamlit
    echo.
)

echo Starting Soccer dashboard...
echo.

REM Navigate to the script's directory first
cd /d "%~dp0"

REM Then navigate to dashboards folder
if not exist "..\dashboards\dashboard_soccer.py" (
    echo ERROR: Cannot find dashboard_soccer.py
    echo Current directory: %cd%
    echo Looking for: ..\dashboards\dashboard_soccer.py
    pause
    exit /b 1
)

cd ..\dashboards
python -m streamlit run dashboard_soccer.py

echo.
echo ==========================================
if errorlevel 1 (
    echo ERROR: Dashboard failed to start!
    echo Check the error message above.
) else (
    echo Dashboard closed.
)
echo.
pause


