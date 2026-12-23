@echo off
setlocal
cd /d "%~dp0"
echo Starting the fixed AgentDojo local-model comparison. Keep Docker Desktop and Ollama running.
python -I -X utf8 "%~dp0scripts\agentdojo_live_host.py" %*
exit /b %ERRORLEVEL%
