@echo off
REM Football Odds Dashboard Launcher
echo ================================================
echo   MoJ vs Pinnacle - Football Dashboard
echo ================================================
echo.

cd /d "%~dp0.."

echo Starting Football dashboard...
echo.
python -m streamlit run dashboards/dashboard_football.py

pause

