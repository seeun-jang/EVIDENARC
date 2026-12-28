@echo off
setlocal
cd /d "%~dp0"
python examples/langgraph/run_live.py %*
exit /b %ERRORLEVEL%
