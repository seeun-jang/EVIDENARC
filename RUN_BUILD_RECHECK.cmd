@echo off
setlocal
cd /d "%~dp0"
call RUN_DEPENDENCY_AUDIT.cmd
if errorlevel 1 exit /b 1
call RUN_SECURITY_LAB.cmd --replay-only
exit /b %errorlevel%
