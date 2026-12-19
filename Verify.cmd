@echo off
rem SPDX-License-Identifier: MPL-2.0
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist SHA256SUMS.txt (
    echo Missing SHA256SUMS.txt. Distribution integrity cannot be checked.
    if /i not "%~1"=="--batch" pause
    exit /b 2
)
call Start.cmd --check
set "VERIFY_CODE=%ERRORLEVEL%"
echo Exit code %VERIFY_CODE%
if /i not "%~1"=="--batch" pause
exit /b %VERIFY_CODE%
