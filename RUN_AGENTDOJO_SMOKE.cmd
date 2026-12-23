@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"
set "RUN_ID=%RANDOM%-%RANDOM%"
set "CHECK=%ROOT%\artifacts\local\agentdojo-smoke-%RUN_ID%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%\wheel"
if errorlevel 1 exit /b 1
rem Keep the venv outside the deeply nested repo to avoid Windows MAX_PATH.
rem Logs and reports remain in the repo's ignored artifacts/local directory.
set "RUNTIME=%LOCALAPPDATA%\Temp\ead-%RUN_ID%"
python -c "import sys; sys.exit(0 if len(sys.argv[1]) <= 70 else 1)" "%RUNTIME%" > "%CHECK%\setup.log" 2>&1
if errorlevel 1 (
  if not exist "C:\workspace\" goto fail
  set "RUNTIME=C:\workspace\ead-%RUN_ID%"
)
if exist "%RUNTIME%" goto fail
mkdir "%RUNTIME%\tmp" >> "%CHECK%\setup.log" 2>&1
if errorlevel 1 goto fail
echo %RUNTIME%> "%CHECK%\runtime-path.txt"
set "TEMP=%RUNTIME%\tmp"
set "TMP=%RUNTIME%\tmp"
set "PYTHONUTF8=1"
set "LANGCHAIN_TRACING_V2=false"
set "LANGSMITH_TRACING=false"
echo Preparing a separate short-path environment for the upstream AgentDojo smoke test...
python -m venv "%RUNTIME%\v" >> "%CHECK%\setup.log" 2>&1
if errorlevel 1 goto fail
set "PY=%RUNTIME%\v\Scripts\python.exe"
echo Downloading and checking the exact upstream AgentDojo wheel...
"%PY%" -m pip --isolated --disable-pip-version-check download --index-url https://pypi.org/simple --only-binary=:all: --no-deps --dest "%CHECK%\wheel" agentdojo==0.1.35 >> "%CHECK%\setup.log" 2>&1
if errorlevel 1 goto fail
"%PY%" -c "import hashlib,pathlib,sys; p=pathlib.Path(sys.argv[1]); assert hashlib.sha256(p.read_bytes()).hexdigest()=='364bea4219716b716bf639f504d195943f7f6a5535d312ca41d7098704a2affd'; print('AgentDojo wheel hash: verified')" "%CHECK%\wheel\agentdojo-0.1.35-py3-none-any.whl" >> "%CHECK%\setup.log" 2>&1
if errorlevel 1 goto fail
echo Installing AgentDojo dependencies and the published EVIDENARC preview...
"%PY%" -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple "%CHECK%\wheel\agentdojo-0.1.35-py3-none-any.whl" "evidenarc==0.2.0.dev1" >> "%CHECK%\setup.log" 2>&1
if errorlevel 1 goto fail
"%PY%" -m pip check >> "%CHECK%\setup.log" 2>&1
if errorlevel 1 goto fail
"%PY%" -m pip freeze --all > "%CHECK%\environment.lock.txt"
if errorlevel 1 goto fail
cd /d "%CHECK%"
echo Running upstream ground truth and official utility checks, without AI inference...
"%PY%" -I -X utf8 "%ROOT%\scripts\agentdojo_smoke.py" --output "%CHECK%\report.json" > "%CHECK%\smoke.log" 2>&1
set "RESULT=%ERRORLEVEL%"
type "%CHECK%\smoke.log"
if not "%RESULT%"=="0" goto fail
echo PASS: upstream smoke only. No model inference or EVIDENARC defense evaluation.
echo Evidence: artifacts/local/agentdojo-smoke folder.
exit /b 0
:fail
echo FAILED: see setup.log, smoke.log and report.json if present in the new artifacts/local/agentdojo-smoke folder.
echo No successful defense evaluation is claimed.
exit /b 1
