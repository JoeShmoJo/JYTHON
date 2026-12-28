@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\AppData\Local\miniconda3\envs\hydro13Nov2026\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" rebuild_hcr_report.py
if errorlevel 1 (
  pause
  exit /b 1
)
start "" "HCR_IRRM_Report.html"
