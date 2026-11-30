@echo off
REM runs every sport once, then opens the dashboard
cd /d "%~dp0.."
python run.py
start "sharpline dashboard" python run.py --dashboard
