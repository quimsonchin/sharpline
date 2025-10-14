@echo off
REM Run the Basketball Odds Comparison Dashboard
echo Starting Basketball Odds Comparison Dashboard...
echo.
echo Dashboard will open in your default browser
echo Press Ctrl+C to stop the dashboard
echo.

cd /d "%~dp0"
python -m streamlit run dashboard_basketball.py

pause
