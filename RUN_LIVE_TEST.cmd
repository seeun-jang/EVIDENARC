@echo off
setlocal
cd /d "%~dp0"
python -m evidenarc.live --new-run
exit /b %errorlevel%
