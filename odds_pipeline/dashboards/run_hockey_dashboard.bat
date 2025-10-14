@echo off
REM Run the Hockey Odds Comparison Dashboard
echo Starting Hockey Odds Comparison Dashboard...
echo.
echo Dashboard will open in your default browser
echo Press Ctrl+C to stop the dashboard
echo.

cd /d "%~dp0"
python -m streamlit run dashboard_hockey.py

pause
