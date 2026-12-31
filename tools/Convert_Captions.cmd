@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ENV_DIR=%LOCALAPPDATA%\DynamicCaptions\env-312"
if not exist "%ENV_DIR%\python.exe" (
    echo Run Setup_Captions.cmd first.
    goto failed
)
if not "%~2"=="" (
    echo Please drop only one Word document at a time.
    goto failed
)
set "PATH=%ENV_DIR%;%ENV_DIR%\Library\bin;%PATH%"
if "%~1"=="" goto prompt
"%ENV_DIR%\python.exe" -I "%~dp0dynamic_captions.py" "%~f1"
if errorlevel 1 goto failed
goto result
:prompt
"%ENV_DIR%\python.exe" -I "%~dp0dynamic_captions.py"
:result
if errorlevel 1 goto failed
echo Review the audit beside your document. In the copy, press Ctrl+A then F9 twice.
pause
exit /b 0
:failed
echo Conversion did not finish. Check the message above and any audit file.
pause
exit /b 1
