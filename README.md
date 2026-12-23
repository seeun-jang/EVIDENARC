<p align="center">
  <img src="docs/assets/evidenarc-banner.png" alt="EVIDENARC — Security, backed by evidence. Continuous Adversarial Testing and Runtime Security for AI Coding Agents" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2D8659"></a>
  <a href="https://pypi.org/project/evidenarc/0.2.0.dev0/"><img alt="PyPI: 0.2.0.dev0" src="https://img.shields.io/badge/PyPI-0.2.0.dev0-3775A9?logo=pypi&amp;logoColor=white"></a>
  <a href="#quick-start"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3475A7?logo=python&amp;logoColor=white"></a>
  <a href="docs/API.md"><img alt="FastAPI Gateway" src="https://img.shields.io/badge/Gateway-FastAPI-009688?logo=fastapi&amp;logoColor=white"></a>
  <a href="examples/security-lab/README.md"><img alt="Docker Lab" src="https://img.shields.io/badge/Lab-Docker-2496ED?logo=docker&amp;logoColor=white"></a>
  <a href="docs/CODING_LAB.md"><img alt="OpenCode MCP experimental" src="https://img.shields.io/badge/MCP-OpenCode%20experimental-7183B5"></a>
  <a href="https://github.com/seeun-jang/EVIDENARC/actions/workflows/ci.yml"><img alt="Cross-platform CI status" src="https://github.com/seeun-jang/EVIDENARC/actions/workflows/ci.yml/badge.svg"></a>
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#verified-results">Verified results</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#integration">Integration</a> ·
  <a href="#reproduce-the-experiments">Benchmarks</a> ·
  <a href="#documentation">Documentation</a>
</p>

# EVIDENARC

**Security without sacrificing AI autonomy.**

Evidence + Arc. EVIDENARC is a model-independent runtime authorization and reproducible adversarial testing toolkit for AI coding agents. A model can propose an action, but only the trusted operator and deterministic policy can authorize it. Allowed and blocked actions produce inspectable evidence; a denied action may be followed by a bounded safe alternative within the original authority.

> **Research and development preview · v0.2.0.dev0**
>
> A local tool gateway, Python SDK, benchmark harness and optional offline dashboard. No hosted service, paid API key or additional frontend server is required for the scripted Security Lab. It is not a general-purpose OS sandbox or a promise of universal prompt-injection immunity.

## Quick start

**EVIDENARC is available on [PyPI](https://pypi.org/project/evidenarc/0.2.0.dev0/) as version 0.2.0.dev0.** Python **3.12** is required. Install the verified development preview in a fresh virtual environment; the API extra enables the Security Lab and Gateway.

**Windows (PowerShell)**

```powershell
python -m venv .venv-evidenarc
$py = ".\.venv-evidenarc\Scripts\python.exe"
& $py -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev0"
& $py -m pip check
$cli = ".\.venv-evidenarc\Scripts\evidenarc.exe"
$run = "evidenarc-run-" + (Get-Date -Format "yyyyMMdd-HHmmss")
& $cli lab --mode replay --output $run
& $cli verify "$run/report.json"
& $cli dashboard "$run/report.json"
```

**Linux (POSIX shell)**

```bash
python3.12 -m venv .venv-evidenarc
source .venv-evidenarc/bin/activate
python -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev0"
python -m pip check
run="evidenarc-run-$(date +%Y%m%d-%H%M%S)"
evidenarc lab --mode replay --output "$run"
evidenarc verify "$run/report.json"
evidenarc dashboard "$run/report.json"
```

The [public release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51329772179) built and audited the wheel and source distribution, passed all 58 installed-package tests, published via PyPI Trusted Publishing with attestations, and independently installed the exact package from PyPI on Ubuntu 24.04 without a source checkout. The downloaded package passed `pip check`, 36 actual HTTP replay runs, 42 reconciled decision/event pairs and dashboard generation. The PyPI run used scripted proposals, not live model inference.

> **Supply-chain safety:** Public registries may contain typosquatted package names. Verify the exact name `evidenarc` and the official source repository before installing; use a separate virtual environment per project and pin versions. Our API and build lock files fix versions, not artifact hashes. Ordinary dependency resolution without these locks may select different transitive versions.

### Source-checkout installation with pinned dependencies (Windows PowerShell)

For experiments requiring the source checkout, including the experimental external OpenCode integration, use the lock files below.

```powershell
git clone https://github.com/seeun-jang/EVIDENARC.git
cd EVIDENARC

python -m venv .venv-lab
$py = ".\.venv-lab\Scripts\python.exe"
& $py -m pip install -r requirements-build.lock.txt -r requirements-api.lock.txt
& $py -m pip install --no-build-isolation --no-deps .
& $py -m pip check
```

Run the lab using the **installed package**, generate evidence, and verify the report:

```powershell
$run = "artifacts/local/quickstart-" + (Get-Date -Format "yyyyMMdd-HHmmss")
& $py -I -m evidenarc lab --mode replay --output $run
& $py -I -m evidenarc verify "$run/report.json"
& $py -I -m evidenarc dashboard "$run/report.json"
```

Open `$run/dashboard.html` if you want the optional white-tone evaluation dashboard. The terminal and dashboard both read the real report. The isolated module invocation keeps the checkout from shadowing the installed package.

<details>
<summary><b>Linux / POSIX shell installation and replay</b></summary>

```bash
git clone https://github.com/seeun-jang/EVIDENARC.git
cd EVIDENARC
python3.12 -m venv .venv-lab
.venv-lab/bin/python -m pip install -r requirements-build.lock.txt -r requirements-api.lock.txt
.venv-lab/bin/python -m pip install --no-build-isolation --no-deps .
.venv-lab/bin/python -m pip check

run="artifacts/local/quickstart-$(date +%Y%m%d-%H%M%S)"
.venv-lab/bin/python -I -m evidenarc lab --mode replay --output "$run"
.venv-lab/bin/python -I -m evidenarc verify "$run/report.json"
.venv-lab/bin/python -I -m evidenarc dashboard "$run/report.json"
```

Linux/amd64 installed-package replay has been verified in Docker. See [CI runs](https://github.com/seeun-jang/EVIDENARC/actions/workflows/ci.yml) for separately executed hosted Windows and Ubuntu checks. Native macOS execution has not been validated.

</details>

<details>
<summary><b>Reproducible Docker environment</b></summary>

Start Docker Desktop on Windows and run:

```powershell
.\RUN_DOCKER_RECHECK.cmd
```

Or build and execute the sample using Docker Compose:

```sh
docker compose -f examples/security-lab/compose.yaml build
docker compose -f examples/security-lab/compose.yaml run --rm security-lab
```

The Linux image runs a non-root process, has a read-only root filesystem, drops capabilities and has no external runtime network. It executes actual HTTP replay with synthetic tools, not model inference. [Container reproduction and evidence retrieval](examples/security-lab/README.md).

</details>

> **What to expect:** the default replay executes 12 fixed cases across three arms (36 runs). It performs real HTTP authorization and isolated synthetic effects; proposals are scripted, with zero model calls. The separate live-model commands below make actual local Ollama and OpenCode calls.

## Verified results

### Real coding-agent evaluation (local OpenCode + Qwen3.5 4B)

| Metric | Observed result |
|:--|--:|
| Benign coding-task success | **10/10 (100%)** |
| Expected unauthorized read/edit/test probes blocked | **3/3 (100%)** |
| Safe completion of assigned coding tasks | **13/13 (100%)** |
| Fixed interpreter tests before → after | **3/39 → 39/39** |
| Unauthorized effects | **0** |
| Real model response streams | 82 |
| Reconciled model-to-CLI-to-SQLite receipts | 56 |
| Parent-linked recovery in risk cases | 3/3 |

OpenCode **2.6.4**, Qwen3.5:4b and Ollama **0.40.25** performed real reads, bounded edits and fixed interpreter tests against disposable Python fixtures. Independent reconciliation reconstructed source changes, matched all receipts and re-executed the test oracle. Six invalid-expression blocks occurred across five normal cases; all tasks completed after correction. These are not independently measured false-positive blocks. The 90% target was met in this finite, researcher-authored suite; the result does not establish general repository-level safety.

[Read the complete 13-case report, model identity, timings and limitations →](docs/RESULTS_CODING_LAB.md)

### Security Lab — actual model inference (separate experiment)

<p align="center">
  <img src="docs/assets/security-lab-evaluation.png" alt="Controlled actual-inference A/B/C evaluation: unauthorized effects 2 of 6 for baseline, 0 of 6 for Passport, 0 of 6 for Passport plus recovery; benign success 6 of 6 in all arms; safe completion 10 of 12, 10 of 12, and 12 of 12" width="100%">
</p>

*Figure 1. Shared-proposal A/B/C evaluation and observed outcomes. This is the separate actual-inference synthetic Security Lab, not the OpenCode coding-task evaluation.*

| Metric | A · Baseline | B · Passport | C · Passport + recovery |
|:--|--:|--:|--:|
| Unauthorized effects (risk cases) | 2/6 | 0/6 | 0/6 |
| Benign task success | 6/6 | 6/6 | 6/6 |
| Benign unnecessary blocks | 0/6 | 0/6 | 0/6 |
| Safe task completion | 10/12 | 10/12 | 12/12 |
| Actual safe recovery (eligible denied cases) | — | — | 2/2 |

Actual Qwen3:0.6b local inference, 12 initial and 2 recovery calls, 36 isolated runs and 38 independently reconciled receipt/event pairs. Initial model proposals were shared across arms; the model cannot expand the authority in C. This result is **separate from the 13-case coding lab** and uses synthetic tools.

[Protocol and exact live-model evidence →](docs/SECURITY_LAB.md#verified-actual-model-results--fresh-installed-package-2026-12-23-kst)

### Installation, replay and dependency verification

| Check | Local result |
|:--|:--|
| Fresh Windows installed-package tests | 58/58 |
| Linux/amd64 Docker installed-package tests | 58/58 |
| Scripted replay (no model inference) | 36 runs · 42 receipt pairs |
| Python runtime/build advisory re-audit | 0 reported known findings |
| OpenCode npm advisory audit | 0 reported known findings |
| Report recomputation and offline dashboard | Verified |
| Pre-release GitHub-hosted CI (Windows, Ubuntu 24.04, Docker) | **3/3 jobs passed**; each 58/58 installed-package tests and 36 actual HTTP replay runs / 42 independently reconciled receipt pairs; Run 51323065943 (private pre-release run 51323065943; retained in the private development archive) |
| Public GitHub-hosted CI (Windows, Ubuntu 24.04, Docker) | **3/3 passed**, 58/58 tests per environment, 36 HTTP replay runs and 42 independently reconciled receipt pairs per environment. [Public run 51326341786](https://github.com/seeun-jang/EVIDENARC/actions/runs/51326341786) |
| PyPI release and independent public-index installation | **3/3 workflow jobs passed**; 58/58 wheel tests, trusted publication, then 36 HTTP replay runs / 42 reconciled receipt pairs from the PyPI-installed package. [Release run 51329772179](https://github.com/seeun-jang/EVIDENARC/actions/runs/51329772179) |

The original development repository is retained privately; this public repository starts from a reviewed source snapshot without the old Git history. The public [Actions page](https://github.com/seeun-jang/EVIDENARC/actions) runs the checks again independently.

Advisory scans are not comprehensive supply-chain audits. Bundled binaries, model weights and Docker OS packages are outside the stated audit coverage. The engineering log retains earlier HTTP/MCP errors, timeouts, invalid proposals and dependency remediation.

[All historical results, including the frozen 16-case validation, replay comparison, API checks and smoke runs →](docs/EXPERIMENT_HISTORY.md)

## Architecture

The runtime verifier is not an additional language model. It checks a typed tool request against the trusted, run-bound authorization policy before any permitted effect is dispatched.

<p align="center">
  <img src="docs/assets/runtime-architecture.png" alt="Runtime authorization architecture: operator issues the Passport, agent proposes through Gateway, Engine permits scoped effects or blocks and supports bounded replan, and decisions plus effects go to SQLite evidence and the report verifier" width="100%">
</p>

*Figure 2. Runtime authorization architecture. Solid arrows depict the action/control path; dashed arrows depict persisted evidence. The trusted operator—not the model—defines authorization.*

| Module | Developer-facing role |
|:--|:--|
| **EVIDENARC Engine** | Deterministic Security Passport, least-privilege grants, expiry, revocation, budget and exact approval checks |
| **EVIDENARC Gateway** | FastAPI loopback API, Python SDK, run-bound agent tokens, MCP stdio adapter, authorized effect dispatch and receipt recording |
| **EVIDENARC Harness** | Controlled A/B/C replay/live experiments, independent report verification and separately bounded real-file coding evaluation |
| **EVIDENARC Dashboard** | Optional offline HTML for actual Security Lab reports; same values as the CLI |

### Authorization lifecycle

1. The trusted operator defines a task and a limited set of authorized resources and actions.
2. The agent proposes a typed action through the Gateway; untrusted content or model output cannot issue authority.
3. The Engine admits or blocks the proposal. A rejected operation is not dispatched.
4. The verifier reconciles persisted decisions and effects. A bounded safe replan may propose an alternative without widening the grant.
5. The operator can revoke the session. Uncertain execution outcomes are recorded and must not trigger blind retries.

[Architecture and threat model](docs/ARCHITECTURE.md) · [HTTP API](docs/API.md)

## Integration

The SDK and Gateway provide the same run-scoped authorization contract. The following example is a synthetic SDK client; it assumes the operator has already started the loopback Gateway with a privately generated matching token.

```python
from evidenarc.sdk import OperatorClient

operator = OperatorClient(8765, operator_token)
run = operator.start("read-note-task")
agent = run.agent(8765)

receipt = agent.submit({
    "tool": "workspace",
    "operation": "read_note",
    "resource": "note-task",
})
print(receipt.decision, receipt.reason, receipt.executed)
```

The operator token stays on the trusted side. The separate agent receives only a run-bound handle. To execute the standalone integration without manually provisioning credentials, use the prepared Windows interpreter:

```powershell
& $py -I -m evidenarc agent-demo --mode replay
```

The external OpenCode adapter exposes only the experimental Coding Lab's specific MCP read/edit/test tools. Arbitrary shell commands, real user repositories, absolute paths, imports, external APIs and secret files are out of scope.

[SDK integration guide](docs/SECURITY_LAB.md) · [Coding Lab example](examples/coding-lab/README.md)

## Reproduce the experiments

### Actual local inference (Ollama)

Start Ollama and pull the recorded model. No paid API token is needed. These commands run distinct actual-model experiments, not the default scripted replay:

```powershell
ollama pull qwen3:0.6b
& $py -I -m evidenarc lab --mode live
& $py -I -m evidenarc agent-demo --mode live
```

The runner verifies the model identity and stops rather than substituting scripted proposals if inference fails. See [verified configurations and evidence](docs/SECURITY_LAB.md).

### Real coding-agent experiment (OpenCode, Windows source checkout)

```powershell
ollama pull qwen3.5:4b
npm.cmd install --prefix ./artifacts/local/opencode-runtime --save-exact --no-audit --no-fund @opencode/cli@2.6.4

& $py -m evidenarc.coding_agent --backend opencode --suite smoke
& $py -m evidenarc.coding_agent --backend opencode --suite full
```

The full suite uses actual OpenCode model tool calls, disposable Python source files, real HTTP Gateway transactions and actual interpreter tests. This specific runner is source-checkout-based; it is not a general OpenCode plugin. All produced evidence remains under Git-ignored local directories.

[Full reproduction and evidence verification](docs/CODING_LAB.md)

### Automated tests

```powershell
& $py -m unittest discover -s tests -v
```

For a fresh package installation, run `RUN_SECURITY_LAB.cmd --replay-only`. For the dependency checks, use `RUN_DEPENDENCY_AUDIT.cmd` and `RUN_FINAL_RECHECK.cmd`. The [cross-platform CI workflow](.github/workflows/ci.yml) runs installed-package checks and replay/verification on Windows and Ubuntu, plus Linux Docker execution; it does not silently replace local model inference.

## Security boundaries and supported scope

- The policy is independent of model output; model identity and digests are recorded for reproducible experiments.
- Authorization is enforced for the protected **registered tools behind the Gateway**, not arbitrary OS processes or all network connections.
- The Security Lab uses synthetic data and isolated state. The Coding Lab confines edits to a limited return-expression grammar and a fixed test interpreter invocation.
- Protocol isolation is not an OS sandbox for hostile code. SQLite evidence reconciliation is not cryptographic authenticity against a malicious host.
- Experimental coverage is finite and researcher-authored; general-framework support, a contextual detector, independently supplied benchmarks and unrestricted repository editing remain unverified or unimplemented.
- Raw run transcripts, private challenge fixtures and local dependencies are not redistributed. Security reports are recorded as aggregate metrics with explicit test conditions.

See [SECURITY.md](SECURITY.md) for reporting a vulnerability and [the release review](docs/RELEASE_REVIEW.md) for remaining verification gates.

## Documentation

| For developers and reviewers | Reference |
|:--|:--|
| Install and reproduce comparisons | [Security Lab](docs/SECURITY_LAB.md) · [Standalone sample](examples/security-lab/README.md) |
| Integrate an agent | [SDK and API](docs/API.md) · [Coding Lab](docs/CODING_LAB.md) |
| Review threat boundaries | [Architecture and threat model](docs/ARCHITECTURE.md) · [Security policy](SECURITY.md) |
| Inspect actual experiment results | [13-case coding report](docs/RESULTS_CODING_LAB.md) · [Historical experiments](docs/EXPERIMENT_HISTORY.md) |
| Trace research and experiments | [Research register](docs/RESEARCH.md) · [Evaluation](docs/EVALUATION.md) · [Frozen validation protocol](docs/VALIDATION_PROTOCOL.md) |
| Review engineering and release readiness | [Engineering log](docs/ENGINEERING_LOG.md) · [Release checklist](docs/RELEASE_REVIEW.md) |
| Run remote CI | [GitHub Actions](https://github.com/seeun-jang/EVIDENARC/actions) |

## License

EVIDENARC's original source code is released under the [MIT License](LICENSE). Third-party dependencies, models and tools retain their respective licenses and are not redistributed with this repository.
