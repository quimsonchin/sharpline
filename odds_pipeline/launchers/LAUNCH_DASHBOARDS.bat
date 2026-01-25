@echo off
color 0A
echo ========================================================
echo     SPORTS ODDS COMPARISON - DASHBOARD LAUNCHER
echo ========================================================
echo.
echo Available Dashboards:
echo.
echo [1] Soccer      - Moneyline (1X2) comparison
echo [2] Tennis      - Moneyline (2-way) comparison
echo [3] Hockey      - Moneyline (2-way) comparison
echo [4] Basketball  - Moneyline + Point Spreads
echo [5] Football    - Moneyline (2-way) comparison (NFL, CFL, College)
echo.
echo [0] Exit
echo.
echo ========================================================
echo.

set /p choice="Enter your choice (0-5): "

if "%choice%"=="1" (
    echo.
    echo Launching Soccer Dashboard...
    start "" "%~dp0run_soccer_dashboard.bat"
    goto end
)

if "%choice%"=="2" (
    echo.
    echo Launching Tennis Dashboard...
    start "" "%~dp0run_tennis_dashboard.bat"
    goto end
)

if "%choice%"=="3" (
    echo.
    echo Launching Hockey Dashboard...
    start "" "%~dp0run_hockey_dashboard.bat"
    goto end
)

if "%choice%"=="4" (
    echo.
    echo Launching Basketball Dashboard...
    start "" "%~dp0run_basketball_dashboard.bat"
    goto end
)

if "%choice%"=="5" (
    echo.
    echo Launching Football Dashboard...
    start "" "%~dp0run_football_dashboard.bat"
    goto end
)

if "%choice%"=="0" (
    echo.
    echo Exiting...
    goto end
)

echo.
echo Invalid choice! Please enter a number between 0 and 5.
pause
goto end

:end

