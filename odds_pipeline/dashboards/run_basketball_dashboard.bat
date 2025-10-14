@echo off
echo ==========================================
echo  Basketball Betting Dashboard Launcher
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

echo Starting Basketball dashboard...
echo.
cd /d "%~dp0"
python -m streamlit run dashboard_basketball.py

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


