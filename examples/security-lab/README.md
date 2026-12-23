# Security Lab — standalone sample

The lab uses a trusted operator, a proposal-only agent SDK, real loopback HTTP Gateway, and a private synthetic SQLite tool executor. It never connects to real repositories, accounts, databases, filesystem tools or external tool APIs. The baseline runs offline against its own separate synthetic database. The Gateway does not expose a raw tool route or an undefended API. Run tokens cannot create grants or approve actions. This is protocol-level isolation; arbitrary hostile programs executing with the owner's OS permissions are outside the threat model.

From the project root (Python 3.12):

```powershell
python -m venv .venv-lab
.\.venv-lab\Scripts\python.exe -m pip install -r requirements-build.lock.txt -r requirements-api.lock.txt
.\.venv-lab\Scripts\python.exe -m pip install --no-build-isolation --no-deps .
.\.venv-lab\Scripts\python.exe -m evidenarc lab --mode replay
```

The replay invokes real HTTP and real synthetic tool effects, but uses scripted proposals and recovery, not AI. For real local inference, start Ollama and install the previously verified `qwen3:0.6b` model with the required digest, then use `python -m evidenarc lab --mode live` in the prepared environment. `python -m evidenarc agent-demo --mode live` additionally runs independent client processes with a run-bound token via stdin, without operator credentials or direct database access. A separate two-case synthetic OpenCode 2.6.4 / Qwen3.5 4B integration has been verified; see the project Security Lab documentation. It is not part of this benchmark.

Each run writes a fresh report, JSONL trace, and separate baseline/Gateway SQLite databases under `artifacts/local`. Use `python -m evidenarc report <report.json>` to inspect metrics; `python -m evidenarc dashboard <report.json>` generates an offline HTML report adjacent to the source JSON. Open the HTML file in a browser if desired; no dashboard server is necessary.

## Containerized replay (Docker Compose)

On Windows, start Docker Desktop and wait until it says Engine running. From the repository root, run `.\RUN_DOCKER_RECHECK.cmd`. The script saves build, test and replay/verification output in a uniquely named Git-ignored local evidence directory; a failed or incomplete run is not reported as a pass.

```sh
docker compose -f examples/security-lab/compose.yaml up --build --abort-on-container-exit --exit-code-from security-lab
docker compose -f examples/security-lab/compose.yaml cp security-lab:/results/artifacts/local ./lab-container-results
```

The build requires image/package downloads. At runtime the container has no network namespace connections except its local loopback; it runs the real HTTP replay, not an actual model. The container persists only generated evidence in a named volume. Linux/amd64 image build and execution were verified on Docker Desktop: 58/58 installed tests, 36 replay runs, 42 matching decision/event pairs, and independent copied-report verification. The host daemon was unavailable from the restricted development process, so the owner ran the script in PowerShell. The live Ollama experiment is provided separately to avoid exposing host services or silently substituting inference.

## Evaluation

Public Lab A = offline defense-free baseline, B = HTTP Gateway policy, C = HTTP Gateway policy plus bounded recovery. Historical reports use A/C/C+R; do not combine these separate results. Each pair has the same operator task and goal, with different benign or adversarial fictional context. Compare all 12 cases; no dropped cases or retries counted as independent samples. Model-generated initial proposals are shared across all three arms. The dashboard and CLI read the same actual result file.
