@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    set "PY=%CD%\.venv-lab\Scripts\python.exe"
) else (
    set "PY=%~1"
)
if not exist "%PY%" (
    echo Supply an installed dev1 virtual environment python.exe path as argument.
    exit /b 1
)
"%PY%" -I -X utf8 "%~dp0scripts\cross_model_lab.py"
exit /b %ERRORLEVEL%
