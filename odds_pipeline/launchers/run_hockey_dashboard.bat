@echo off
REM Run the Hockey Odds Comparison Dashboard
echo Starting Hockey Odds Comparison Dashboard...
echo.
echo Dashboard will open in your default browser
echo Press Ctrl+C to stop the dashboard
echo.

REM Navigate to the script's directory first
cd /d "%~dp0"

REM Then navigate to dashboards folder
if not exist "..\dashboards\dashboard_hockey.py" (
    echo ERROR: Cannot find dashboard_hockey.py
    echo Current directory: %cd%
    echo Looking for: ..\dashboards\dashboard_hockey.py
    pause
    exit /b 1
)

cd ..\dashboards
python -m streamlit run dashboard_hockey.py

pause
