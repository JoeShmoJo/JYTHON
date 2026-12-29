@echo off
setlocal
rem Use absolute paths because CMD cannot use a UNC working directory.
set "PY=%USERPROFILE%\AppData\Local\miniconda3\envs\hydro13Nov2026\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -B "%~dp0rebuild_hcr_report.py"
if errorlevel 1 (
  pause
  exit /b 1
)
start "" "%~dp0output\HCR_IRRM_Report.html"
