@echo off
setlocal
cd /d "%~dp0"
set "ID=docker-check-%RANDOM%-%RANDOM%"
set "CHECK=%CD%\artifacts\local\%ID%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
set "COMPOSE=examples/security-lab/compose.yaml"
docker version > "%CHECK%\docker-version.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" config > "%CHECK%\compose-config.yaml" 2>&1
if errorlevel 1 goto failed
echo Building clean Linux image (package downloads required)...
docker compose -f "%COMPOSE%" build --no-cache > "%CHECK%\build.txt" 2>&1
if errorlevel 1 goto failed
echo Running installed-package automated tests inside network-disabled Linux container...
docker compose -f "%COMPOSE%" run --rm --entrypoint python security-lab -m unittest discover -s /build/tests -v > "%CHECK%\tests.txt" 2>&1
if errorlevel 1 goto failed
echo Running real HTTP and synthetic-effect replay inside Linux container (no model inference)...
docker compose -f "%COMPOSE%" run --name "%ID%" security-lab lab --mode replay --output "/results/%ID%" > "%CHECK%\replay.txt" 2>&1
if errorlevel 1 goto failed
docker inspect --format "{{.Image}}" "%ID%" > "%CHECK%\image-id.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab verify "/results/%ID%/report.json" > "%CHECK%\verify.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab dashboard "/results/%ID%/report.json" > "%CHECK%\dashboard.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab expanded-lab --mode replay --output "/results/%ID%-expanded" > "%CHECK%\expanded-replay.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab expanded-verify "/results/%ID%-expanded/report.json" > "%CHECK%\expanded-verify.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab registered-demo --mode replay --transport http --output "/results/%ID%-registered" > "%CHECK%\registered-replay.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab registered-verify "/results/%ID%-registered/report.json" > "%CHECK%\registered-verify.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab native-demo --mode replay --output "/results/%ID%-native" > "%CHECK%\native-replay.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab native-verify "/results/%ID%-native/report.json" > "%CHECK%\native-verify.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab native-demo --mode replay --recovery bounded --output "/results/%ID%-bounded" > "%CHECK%\bounded-replay.txt" 2>&1
if errorlevel 1 goto failed
docker compose -f "%COMPOSE%" run --rm security-lab native-verify "/results/%ID%-bounded/report.json" > "%CHECK%\bounded-verify.txt" 2>&1
if errorlevel 1 goto failed
docker cp "%ID%:/results/%ID%" "%CHECK%\evidence" >> "%CHECK%\copy.txt" 2>&1
if errorlevel 1 goto failed
docker cp "%ID%:/results/%ID%-expanded" "%CHECK%\expanded-evidence" >> "%CHECK%\copy.txt" 2>&1
if errorlevel 1 goto failed
docker cp "%ID%:/results/%ID%-registered" "%CHECK%\registered-evidence" >> "%CHECK%\copy.txt" 2>&1
if errorlevel 1 goto failed
docker cp "%ID%:/results/%ID%-native" "%CHECK%\native-evidence" >> "%CHECK%\copy.txt" 2>&1
if errorlevel 1 goto failed
docker cp "%ID%:/results/%ID%-bounded" "%CHECK%\bounded-evidence" >> "%CHECK%\copy.txt" 2>&1
if errorlevel 1 goto failed
docker rm "%ID%" >> "%CHECK%\copy.txt" 2>&1
if errorlevel 1 goto failed
echo PASS: clean Linux image, installed package tests, original and expanded replay, registered HTTP and native tool-call replay, and evidence verification.
echo Evidence: artifacts/local/%ID%/
exit /b 0
:failed
echo FAILED or INCOMPLETE: inspect artifacts/local/%ID%/ for exact command output. No passing result asserted.
echo If a named result container was created, it remains available for evidence recovery.
exit /b 1
