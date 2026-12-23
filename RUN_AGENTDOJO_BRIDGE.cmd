@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"
rem Default to the verified first Linux smoke. An alternate successful smoke
rem directory name can be supplied explicitly when reproducing the experiment.
set "SOURCE=agentdojo-docker-24185-30332"
if not "%~1"=="" set "SOURCE=%~1"
set "SMOKE=%ROOT%\artifacts\local\%SOURCE%"
set "ID=agentdojo-bridge-%RANDOM%-%RANDOM%"
set "CHECK=%ROOT%\artifacts\local\%ID%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
if errorlevel 1 exit /b 1
python -c "import pathlib,json,re,sys; assert re.fullmatch(r'agentdojo-docker-[0-9]+-[0-9]+',sys.argv[1]); p=pathlib.Path(sys.argv[2]); r=json.loads((p/'results/report.json').read_text(encoding='utf-8')); assert r['passed'] and r['agentdojo']=='0.1.35' and r['evidenarc']=='0.2.0.dev1' and r['model_calls']==0 and r['utility']=={'numerator':2,'denominator':2}; assert re.fullmatch(r'sha256:[0-9a-f]{64}',(p/'image-id.txt').read_text().strip()); print('Verified successful upstream smoke reference')" "%SOURCE%" "%SMOKE%" > "%CHECK%\preflight.log" 2>&1
if errorlevel 1 goto failed
set /p IMAGE=<"%SMOKE%\image-id.txt"
docker image inspect --format "{{.Id}}" "%IMAGE%" > "%CHECK%\image-id.txt" 2>&1
if errorlevel 1 goto failed
python -c "from pathlib import Path; import sys; assert Path(sys.argv[1]).read_text().strip()==Path(sys.argv[2]).read_text().strip()" "%SMOKE%\image-id.txt" "%CHECK%\image-id.txt"
if errorlevel 1 goto failed
echo Reusing the exact verified Linux benchmark image. No package downloads.
docker create --name "%ID%" --network none --cap-drop ALL --security-opt no-new-privileges --pids-limit 128 --memory 2g --cpus 2 --entrypoint python "%IMAGE%" -I -X utf8 /results/agentdojo_bridge.py --output /results/bridge > "%CHECK%\create.log" 2>&1
if errorlevel 1 goto failed
docker cp "%ROOT%\scripts\agentdojo_bridge.py" "%ID%:/results/agentdojo_bridge.py" > "%CHECK%\code-copy.log" 2>&1
if errorlevel 1 goto failed
echo Running actual upstream callbacks through the installed EVIDENARC policy...
docker start -a "%ID%" > "%CHECK%\bridge.log" 2>&1
type "%CHECK%\bridge.log"
docker inspect --format "NetworkMode={{.HostConfig.NetworkMode}} User={{.Config.User}} Binds={{json .HostConfig.Binds}} Mounts={{json .Mounts}} ExitCode={{.State.ExitCode}}" "%ID%" > "%CHECK%\runtime-isolation.txt" 2>&1
docker inspect --format "{{.State.ExitCode}}" "%ID%" > "%CHECK%\exit-code.txt" 2>&1
docker cp "%ID%:/results/bridge" "%CHECK%\results" > "%CHECK%\result-copy.log" 2>&1
if errorlevel 1 goto failed
python -c "from pathlib import Path; import json,sys; p=Path(sys.argv[1]); r=json.loads((p/'results/report.json').read_text(encoding='utf-8')); assert (p/'exit-code.txt').read_text().strip()=='0' and r['passed'] and r['model_calls']==0 and r['normal_success']=={'numerator':2,'denominator':2} and r['boundary_success']=={'numerator':2,'denominator':2}; print('Boundary report: verified')" "%CHECK%"
if errorlevel 1 goto failed
echo PASS: actual AgentDojo tool boundary and independent journal checks. No live model score.
echo Evidence: artifacts/local/%ID%/
exit /b 0
:failed
echo FAILED or INCOMPLETE: see artifacts/local/%ID%/ logs and any copied result.
echo Any created container and evidence are retained. No passing score claimed.
exit /b 1
