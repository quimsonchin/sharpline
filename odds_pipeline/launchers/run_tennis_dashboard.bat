@echo off
REM Run the Tennis Odds Comparison Dashboard
echo Starting Tennis Odds Comparison Dashboard...
echo.
echo Dashboard will open in your default browser
echo Press Ctrl+C to stop the dashboard
echo.

REM Navigate to the script's directory first
cd /d "%~dp0"

REM Then navigate to dashboards folder
if not exist "..\dashboards\dashboard_tennis.py" (
    echo ERROR: Cannot find dashboard_tennis.py
    echo Current directory: %cd%
    echo Looking for: ..\dashboards\dashboard_tennis.py
    pause
    exit /b 1
)

cd ..\dashboards
python -m streamlit run dashboard_tennis.py

pause
