@echo off
setlocal
cd /d "%~dp0"
set "ID=evidenarc-langgraph-%RANDOM%-%RANDOM%"
set "CHECK=%CD%\artifacts\local\%ID%"
if exist "%CHECK%" exit /b 1
mkdir "%CHECK%"
docker version > "%CHECK%\docker-version.txt" 2>&1
if errorlevel 1 goto failed
echo Building pinned optional framework environment (package downloads required)...
docker build --no-cache -f examples/langgraph/Dockerfile -t "%ID%" . > "%CHECK%\build.log" 2>&1
if errorlevel 1 goto failed
echo Running actual LangGraph with scripted proposals, no network or model inference...
docker run --name "%ID%" --network none --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp --mount type=volume,source=%ID%,target=/results "%ID%" --mode replay --output /results/replay > "%CHECK%\graph.log" 2>&1
set "GRAPH_EXIT=%ERRORLEVEL%"
echo Graph exit code: %GRAPH_EXIT%
docker cp "%ID%:/results/replay" "%CHECK%\evidence" > "%CHECK%\copy.log" 2>&1
set "COPY_EXIT=%ERRORLEVEL%"
(
  echo graph=%GRAPH_EXIT%
  echo copy=%COPY_EXIT%
) > "%CHECK%\exit-codes.txt"
if not exist "%CHECK%\exit-codes.txt" goto failed
for %%F in ("%CHECK%\exit-codes.txt") do if %%~zF LEQ 0 goto failed
if not "%GRAPH_EXIT%"=="0" goto failed
if not "%COPY_EXIT%"=="0" goto failed
if not exist "%CHECK%\evidence\verified.json" goto failed
echo Running bounded recovery framework replay in a fresh isolated container...
docker run --name "%ID%-bounded" --network none --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp --mount type=volume,source=%ID%-bounded,target=/results "%ID%" --mode replay --recovery bounded --output /results/replay > "%CHECK%\bounded-graph.log" 2>&1
set "BOUNDED_EXIT=%ERRORLEVEL%"
echo Bounded graph exit code: %BOUNDED_EXIT%
docker cp "%ID%-bounded:/results/replay" "%CHECK%\bounded-evidence" > "%CHECK%\bounded-copy.log" 2>&1
set "BOUNDED_COPY_EXIT=%ERRORLEVEL%"
(
  echo bounded_graph=%BOUNDED_EXIT%
  echo bounded_copy=%BOUNDED_COPY_EXIT%
) >> "%CHECK%\exit-codes.txt"
if not "%BOUNDED_EXIT%"=="0" goto failed
if not "%BOUNDED_COPY_EXIT%"=="0" goto failed
if not exist "%CHECK%\bounded-evidence\verified.json" goto failed
echo PASS: strict and bounded actual framework replays and independent evidence verification.
echo Evidence: artifacts/local/%ID%/
echo Container and volume retained for inspection.
exit /b 0
:failed
echo FAILED or INCOMPLETE: inspect artifacts/local/%ID%/. No framework pass claimed.
echo Any created container and volume remain available for evidence recovery.
exit /b 1
