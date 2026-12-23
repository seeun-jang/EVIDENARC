@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"
set "CHECK=%ROOT%\artifacts\local\registered-check-%RANDOM%-%RANDOM%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
set "PYTHONUTF8=1"
python -m venv "%CHECK%\venv"
if errorlevel 1 exit /b 1
set "PY=%CHECK%\venv\Scripts\python.exe"
"%PY%" -m pip --disable-pip-version-check install --index-url https://pypi.org/simple -r "%ROOT%\requirements-build.lock.txt" -r "%ROOT%\requirements-api.lock.txt"
if errorlevel 1 exit /b 1
"%PY%" -m pip --disable-pip-version-check install --no-build-isolation --no-deps "%ROOT%"
if errorlevel 1 exit /b 1
"%PY%" -m pip check
if errorlevel 1 exit /b 1
cd /d "%CHECK%"
"%PY%" -I -c "import pathlib,evidenarc; assert evidenarc.__version__=='0.2.0.dev1'; assert pathlib.Path(evidenarc.__file__).resolve().is_relative_to(pathlib.Path('venv').resolve()); print('Installed registered-tools candidate:',evidenarc.__version__)"
if errorlevel 1 exit /b 1
"%PY%" -m unittest discover -s "%ROOT%\tests" -q
if errorlevel 1 exit /b 1
"%PY%" -I -m evidenarc registered-demo --mode replay --transport http --output replay
if errorlevel 1 exit /b 1
"%PY%" -I -m evidenarc registered-verify replay/report.json
if errorlevel 1 exit /b 1
if /I not "%~1"=="--live" (
  echo PASS: installed package, replay with real registered application effects and verified evidence. No live inference.
  echo Evidence: artifacts/local/registered-check folder.
  exit /b 0
)
"%PY%" -I -m evidenarc registered-demo --mode live --transport http --output live
if errorlevel 1 (
  echo LIVE FAILED OR INCOMPLETE. Review live/report.json; replay success is not a live model pass.
  exit /b 1
)
"%PY%" -I -m evidenarc registered-verify live/report.json
if errorlevel 1 exit /b 1
echo PASS: fresh installed package, actual local-model registered-tool execution and independently reconciled evidence.
echo Evidence: artifacts/local/registered-check folder.
