@echo off
setlocal
cd /d "%~dp0"
python "%~dp0scripts\run_helpdesk_pypi.py" %*
exit /b %ERRORLEVEL%
