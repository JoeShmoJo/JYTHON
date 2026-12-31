@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ENV_DIR=%LOCALAPPDATA%\DynamicCaptions\env-312"
set "CONDA_BIN="
if defined CONDA_EXE if exist "%CONDA_EXE%" set "CONDA_BIN=%CONDA_EXE%"
if not defined CONDA_BIN for %%F in (conda.exe) do set "CONDA_BIN=%%~$PATH:F"
for %%D in ("%USERPROFILE%" "%LOCALAPPDATA%" "%LOCALAPPDATA%\Programs" "%ProgramData%" "%ProgramFiles%" "%SystemDrive%\.") do (
    for %%N in (Miniforge3 Miniconda3 Anaconda3) do (
        if not defined CONDA_BIN if exist "%%~D\%%N\Scripts\conda.exe" set "CONDA_BIN=%%~D\%%N\Scripts\conda.exe"
    )
)
if exist "%ENV_DIR%\python.exe" goto verify
if exist "%ENV_DIR%" goto incomplete
if not defined CONDA_BIN (
    echo Open Anaconda Prompt or Miniforge Prompt from Start. Drag Setup_Captions.cmd into that window and press Enter.
    goto failed
)
echo Creating a private environment for Dynamic Captions.
echo Using "%CONDA_BIN%"
"%CONDA_BIN%" create --yes --prefix "%ENV_DIR%" --override-channels -c conda-forge python=3.12 python-docx=1.2.0
if errorlevel 1 goto failed
:verify
set "PATH=%ENV_DIR%;%ENV_DIR%\Library\bin;%PATH%"
"%ENV_DIR%\python.exe" -I -c "import docx,sys; from docx import Document; assert docx.__version__=='1.2.0'; Document(); print('Python',sys.version.split()[0],'python-docx',docx.__version__)"
if errorlevel 1 goto incomplete
"%ENV_DIR%\python.exe" -I "%~dp0dynamic_captions.py" --help >nul
if errorlevel 1 goto failed
echo Ready. Drop one DOCX file onto Convert_Captions.cmd or double-click it.
pause
exit /b 0
:incomplete
echo Check the existing environment at "%ENV_DIR%". See START_HERE.txt.
:failed
echo Setup did not finish. See START_HERE.txt.
pause
exit /b 1
