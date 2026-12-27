@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"
set "CHECK=%ROOT%\artifacts\local\install-check-%RANDOM%-%RANDOM%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
python -m venv "%CHECK%\venv"
if errorlevel 1 exit /b 1
set "PY=%CHECK%\venv\Scripts\python.exe"
set "PYTHONUTF8=1"
"%PY%" -m pip --disable-pip-version-check install --index-url https://pypi.org/simple --upgrade pip==26.3.1
if errorlevel 1 exit /b 1
"%PY%" -m pip --disable-pip-version-check install --index-url https://pypi.org/simple -r "%ROOT%\requirements-build.lock.txt" -r "%ROOT%\requirements-api.lock.txt"
if errorlevel 1 exit /b 1
"%PY%" -m pip --disable-pip-version-check install --no-build-isolation --no-deps "%ROOT%"
if errorlevel 1 exit /b 1
"%PY%" -m pip check
if errorlevel 1 exit /b 1
cd /d "%CHECK%"
"%PY%" -c "import pathlib,evidenarc; p=pathlib.Path(evidenarc.__file__).resolve(); assert p.is_relative_to(pathlib.Path('venv').resolve()); print('Installed package verified:',evidenarc.__version__)"
if errorlevel 1 exit /b 1
"%PY%" -m unittest discover -s "%ROOT%\tests" -q
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc lab --mode replay --output replay
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc verify replay/report.json
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc dashboard replay/report.json
if errorlevel 1 exit /b 1
if /I "%~1"=="--replay-only" (
  goto replay_extra
)
"%PY%" -m evidenarc lab --mode live --output live
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc verify live/report.json
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc dashboard live/report.json
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc agent-demo --mode live --output agent-demo
if errorlevel 1 exit /b 1
echo PASS: installed package, actual model benchmark, independent SDK agent demo, and dashboard.
echo Evidence is stored in the fresh install-check directory under artifacts/local.
exit /b 0
:replay_extra
"%PY%" -m evidenarc expanded-lab --mode replay --output expanded-replay
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc expanded-verify expanded-replay/report.json
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc registered-demo --mode replay --transport http --output registered-replay
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc registered-verify registered-replay/report.json
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc native-demo --mode replay --output native-replay
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc native-verify native-replay/report.json
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc native-demo --mode replay --recovery bounded --output bounded-replay
if errorlevel 1 exit /b 1
"%PY%" -m evidenarc native-verify bounded-replay/report.json
if errorlevel 1 exit /b 1
echo PASS: fresh installed package, tests, original, expanded, registered HTTP, native and bounded recovery replays. No new model inference.
exit /b 0
