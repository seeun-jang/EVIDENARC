@echo off
setlocal
cd /d "%~dp0"
set "CHECK=%CD%\artifacts\local\candidate-check-%RANDOM%-%RANDOM%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
echo Running fresh Windows installed-package tests and three replay checks...
call RUN_SECURITY_LAB.cmd --replay-only > "%CHECK%\windows-install-replay.log" 2>&1
set "WIN_EXIT=%ERRORLEVEL%"
cd /d "%~dp0"
echo Windows installed-package recheck exit code: %WIN_EXIT%
echo Running clean Linux Docker environment checks...
call RUN_DOCKER_RECHECK.cmd > "%CHECK%\docker.log" 2>&1
set "DOCKER_EXIT=%ERRORLEVEL%"
cd /d "%~dp0"
echo Linux Docker recheck exit code: %DOCKER_EXIT%
echo Running pinned Python runtime and build dependency advisory audits...
call RUN_DEPENDENCY_AUDIT.cmd > "%CHECK%\dependency-audit.log" 2>&1
set "AUDIT_EXIT=%ERRORLEVEL%"
cd /d "%~dp0"
echo Dependency audit exit code: %AUDIT_EXIT%
(
  echo Windows install: %WIN_EXIT%
  echo Linux Docker: %DOCKER_EXIT%
  echo Dependency audit: %AUDIT_EXIT%
) > "%CHECK%\exit-codes.txt"
if not exist "%CHECK%\exit-codes.txt" exit /b 1
for %%F in ("%CHECK%\exit-codes.txt") do if %%~zF LEQ 0 exit /b 1
echo Evidence: %CHECK%
if not "%WIN_EXIT%"=="0" exit /b 1
if not "%DOCKER_EXIT%"=="0" exit /b 1
if not "%AUDIT_EXIT%"=="0" exit /b 1
echo PASS: local candidate gates returned zero. Inspect evidence before release; no live inference, no publish.
exit /b 0
