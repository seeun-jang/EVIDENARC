@echo off
setlocal
cd /d "%~dp0"
python -m evidenarc.validation
exit /b %errorlevel%
