@echo off
setlocal
cd /d "%~dp0"
echo Starting expanded AgentDojo evaluation. Keep Docker Desktop and local Ollama running.
python -I -X utf8 "%~dp0scripts\agentdojo_expanded_host.py" %*
exit /b %ERRORLEVEL%
