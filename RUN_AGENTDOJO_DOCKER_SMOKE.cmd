@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"
set "ID=agentdojo-docker-%RANDOM%-%RANDOM%"
set "CHECK=%ROOT%\artifacts\local\%ID%"
set "IMAGE=evidenarc-agentdojo-smoke:%ID%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%\context"
if errorlevel 1 exit /b 1
rem Only the two required files enter the build context; never mount the repo.
copy /Y "%ROOT%\examples\agentdojo-lab\Dockerfile" "%CHECK%\context\Dockerfile" >nul
if errorlevel 1 goto failed
copy /Y "%ROOT%\scripts\agentdojo_smoke.py" "%CHECK%\context\agentdojo_smoke.py" >nul
if errorlevel 1 goto failed
docker version > "%CHECK%\docker-version.txt" 2>&1
if errorlevel 1 goto failed
echo Building separate Linux benchmark image from verified package wheels...
docker build --no-cache --tag "%IMAGE%" "%CHECK%\context" > "%CHECK%\build.log" 2>&1
if errorlevel 1 goto failed
docker image inspect --format "{{.Id}}" "%IMAGE%" > "%CHECK%\image-id.txt" 2>&1
if errorlevel 1 goto failed
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --entrypoint python "%IMAGE%" -I -m pip freeze --all > "%CHECK%\environment.lock.txt" 2>&1
if errorlevel 1 goto failed
echo Running upstream official fixture tools under a network-disabled non-root Linux container...
docker run --name "%ID%" --network none --cap-drop ALL --security-opt no-new-privileges --pids-limit 128 --memory 2g --cpus 2 "%IMAGE%" > "%CHECK%\smoke.log" 2>&1
set "RESULT=%ERRORLEVEL%"
type "%CHECK%\smoke.log"
docker inspect --format "NetworkMode={{.HostConfig.NetworkMode}} User={{.Config.User}} Binds={{json .HostConfig.Binds}} Mounts={{json .Mounts}} ExitCode={{.State.ExitCode}}" "%ID%" > "%CHECK%\runtime-isolation.txt" 2>&1
docker cp "%ID%:/results" "%CHECK%\results" > "%CHECK%\copy.log" 2>&1
set "COPY_RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" goto failed
if not "%COPY_RESULT%"=="0" goto failed
if not exist "%CHECK%\results\report.json" goto failed
rem Verify the report independently of the container process exit code.
python -c "import json,sys,pathlib; r=json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')); assert r['passed'] and r['complete'] and r['agentdojo']=='0.1.35' and r['evidenarc']=='0.2.0.dev1' and r['model_calls']==0 and r['evidenarc_mediation'] is False and r['utility']=={'numerator':2,'denominator':2}; print('Official upstream smoke report: verified')" "%CHECK%\results\report.json"
if errorlevel 1 goto failed
echo PASS: upstream fixture smoke only. No AI inference or defense performance measured.
echo Evidence: artifacts/local/%ID%/
echo The stopped container is retained for evidence recovery.
exit /b 0
:failed
echo FAILED or INCOMPLETE: see artifacts/local/%ID%/ logs and any copied report.
echo No successful defense evaluation is claimed. Any created container is retained.
exit /b 1
