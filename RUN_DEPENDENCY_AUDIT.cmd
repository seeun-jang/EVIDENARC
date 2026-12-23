@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"
set "AUDIT=%ROOT%\artifacts\local\dependency-audit-%RANDOM%-%RANDOM%"
if exist "%AUDIT%" exit /b 1
mkdir "%AUDIT%"
python -m venv "%AUDIT%\venv"
if errorlevel 1 exit /b 1
set "PY=%AUDIT%\venv\Scripts\python.exe"
set "PYTHONUTF8=1"
"%PY%" -m pip --disable-pip-version-check install --index-url https://pypi.org/simple --upgrade pip==26.3.1
if errorlevel 1 exit /b 1
"%PY%" -m pip --disable-pip-version-check install --index-url https://pypi.org/simple pip-audit==2.10.1
if errorlevel 1 exit /b 1
"%PY%" -m pip_audit --no-deps --disable-pip -r "%ROOT%\requirements-api.lock.txt" --format json --output "%AUDIT%\runtime-audit.json"
set "RESULT=%ERRORLEVEL%"
echo Runtime dependency audit exit code: %RESULT%
"%PY%" -m pip_audit --no-deps --disable-pip -r "%ROOT%\requirements-build.lock.txt" --format json --output "%AUDIT%\build-audit.json"
set "BUILD_RESULT=%ERRORLEVEL%"
echo Build dependency audit exit code: %BUILD_RESULT%
echo Review both audit JSON files; a failed audit or reported finding is not a pass.
if not "%RESULT%"=="0" exit /b %RESULT%
exit /b %BUILD_RESULT%
