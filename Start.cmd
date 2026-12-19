@echo off
rem SPDX-License-Identifier: MPL-2.0
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "PL_FLAG="
set "PL_DONE="
set "PL_PROBE=yes"
if /i "%~1"=="--check" set "PL_FLAG=--check"
if /i "%~1"=="--no-browser" set "PL_FLAG=--no-browser"
if not exist "launch.py" (
    echo Extract all files from the ZIP into one directory before starting.
    if not defined PL_FLAG pause
    exit /b 2
)
if defined LITE_PYTHON (
    set "PL_TRY=%LITE_PYTHON%"
    call :try
    if defined PL_DONE goto done
    goto absent
)
set "PL_TRY=%CD%\.venv\Scripts\python.exe"
call :try
if defined PL_DONE goto done
if defined VIRTUAL_ENV (
    set "PL_TRY=%VIRTUAL_ENV%\Scripts\python.exe"
    call :try
    if defined PL_DONE goto done
)
for %%X in (python.exe py.exe) do (
    for /f "delims=" %%P in ('%SystemRoot%\System32\where.exe "$PATH:%%X" 2^>nul ^| %SystemRoot%\System32\findstr.exe /I /V /L /C:"\Microsoft\WindowsApps"') do (
        set "PL_TRY=%%P"
        call :try
        if defined PL_DONE goto done
    )
)
goto absent

:try
if not exist "%PL_TRY%" exit /b 1
"%PL_TRY%" -B -X utf8 launch.py %PL_FLAG%
set "PL_RC=%ERRORLEVEL%"
if "%PL_RC%"=="86" exit /b 1
if "%PL_RC%"=="103" exit /b 1
if "%PL_RC%"=="9009" exit /b 1
set "PL_DONE=yes"
exit /b 0

:done
if not "%PL_RC%"=="0" if not defined PL_FLAG pause
exit /b %PL_RC%
:absent
echo 64-bit Python with NumPy not found. See README.md for installation.
echo Set LITE_PYTHON to a compatible python.exe if needed.
if not defined PL_FLAG pause
exit /b 1
