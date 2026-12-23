@echo off
setlocal
cd /d "%~dp0"
set "CHECK=%CD%\artifacts\local\final-check-%RANDOM%-%RANDOM%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
echo Running fresh Windows package install, tests and replay verification (no model inference)...
call RUN_SECURITY_LAB.cmd --replay-only > "%CHECK%\windows-install-replay.txt" 2>&1
set "WIN_EXIT=%ERRORLEVEL%"
echo Windows package recheck exit code: %WIN_EXIT%
echo Running npm advisory audit for pinned external agent runtime...
call npm.cmd audit --prefix ".\artifacts\local\opencode-runtime" --omit=dev --json > "%CHECK%\opencode-audit.json" 2> "%CHECK%\opencode-audit.stderr.txt"
set "NPM_EXIT=%ERRORLEVEL%"
echo OpenCode npm audit exit code: %NPM_EXIT%
echo Windows recheck exit code: %WIN_EXIT% > "%CHECK%\exit-codes.txt"
echo OpenCode npm audit exit code: %NPM_EXIT% >> "%CHECK%\exit-codes.txt"
echo Evidence: %CHECK%
if not "%WIN_EXIT%"=="0" exit /b 1
if not "%NPM_EXIT%"=="0" exit /b 1
echo PASS: Windows installed-package recheck and npm advisory command returned zero. Inspect JSON for coverage.
exit /b 0
