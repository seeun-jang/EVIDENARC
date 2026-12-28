# EVIDENARC

**Security, backed by evidence.**

EVIDENARC is a model-independent runtime authorization and reproducible adversarial testing toolkit for AI coding agents. Its deterministic Security Passport decides whether a typed tool action is permitted before dispatch, records a receipt for allowed and blocked actions, and supports bounded recovery without granting additional authority.

This source describes the **0.2.0.dev5 development candidate**, not production-grade security software. Python 3.12 is required. The API extra installs the local FastAPI Gateways and dependencies needed for the labs. Compared with the published `0.2.0.dev1`, the source adds HTTP admission rechecks, optional run-scoped duplicate-delivery detection, and an expanded 30-case evaluation CLI. The `0.2.0.dev1` preview introduced opt-in registration of application-owned tools. The previous dev3 [release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300) passed build, publication and fresh public PyPI installation verification. Live model experiments remain separate source-checkout evidence.

Dev3 adds a host-owned native tool-call router (Ollama and OpenAI Chat Completions envelopes), a proposal budget, and optional successful-predecessor constraints. See the [native integration guide](https://github.com/seeun-jang/EVIDENARC/blob/main/docs/NATIVE_AGENT_INTEGRATION.md). Dev3 also adds opt-in bounded recovery and an experimental LangChain/LangGraph message bridge; the model-independent core does not install third-party framework dependencies.

Dev4 adds independently verifiable native LangGraph execution evidence, concurrent-boundary regression coverage, and a repository-side FastAPI/SQLite Helpdesk integration example. The documented live Helpdesk test used the already-published dev3 wheel; LangGraph live results are source experiments, not dev4 package inference. See [application integration](https://github.com/seeun-jang/EVIDENARC/blob/main/docs/HELPDESK_INTEGRATION.md) and [LangGraph evaluation](https://github.com/seeun-jang/EVIDENARC/blob/main/docs/LANGGRAPH_LIVE.md).

Dev5 introduces a read-only registered journal audit with invariant checks, a deterministic SHA-256 checkpoint for comparison with a separately retained trusted digest, and explicit review-needed classification for pending/unknown callback outcomes. It cannot authenticate an unanchored log, prove application effects, or resume old authority. Run `evidenarc registered-audit PATH_TO_JOURNAL` with the candidate installed; see [journal audit](https://github.com/seeun-jang/EVIDENARC/blob/main/docs/JOURNAL_AUDIT.md) when the candidate documentation is published.

Dev5 also adds a trusted-host team coordinator with separate run-bound member credentials and individual approval/revocation, and a scripted HTTP/SQLite concurrency laboratory. The candidate commands are `evidenarc team-lab --agents 1 4 8 16 --output team-run` and `evidenarc team-verify team-run/report.json`. No model inference is used; callbacks remain serialized.

## Install and run (in a fresh virtual environment)

```sh
python3.12 -m venv .venv-lab
source .venv-lab/bin/activate
python -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev4"
python -m pip check
evidenarc registered-demo --mode replay --transport http --output registered-run
evidenarc registered-verify registered-run/report.json
evidenarc lab --mode replay --output first-run
evidenarc verify first-run/report.json
evidenarc dashboard first-run/report.json
evidenarc native-demo --mode replay --recovery bounded --output native-run
evidenarc native-verify native-run/report.json
```

The pinned command installs the verified public dev4 preview. Dev5 is an unreleased candidate; the new audit command requires installation from that candidate source, not the public dev4 wheel. Earlier versions remain available for historical reproduction. On Windows PowerShell, create the environment with `python -m venv .venv-lab` and use `.\.venv-lab\Scripts\python.exe -m pip` to install; the console launcher is at `.\.venv-lab\Scripts\evidenarc.exe`.

**Supply-chain safety:** PyPI is a public registry. Check the exact package name `evidenarc`, official source repository and release version before installing; avoid similar-looking names. Use a separate virtual environment for each project and pin versions. For reproducible evaluation, use the repository's `requirements-api.lock.txt` and `requirements-build.lock.txt` as documented on GitHub. These version locks are not wheel-hash locks, and the regular PyPI installation alone can resolve different transitive dependencies.

Use a new output directory per run. The replay is a genuine HTTP authorization and evidence-reconciliation experiment with scripted proposals and synthetic tools; it does not call an AI model. The offline HTML dashboard reads the generated report.

## Register your own application tools

The `evidenarc.registered_tools` SDK lets a trusted application register its own Python callbacks, exact argument schemas and resource-scoped grants. An independent agent submits typed proposals using the proposal-only handle or optional loopback HTTP adapter; the Gateway executes the registered callback once only when authorized. The separate document application uses real SQLite state and a durable intent/outcome journal. Try `evidenarc registered-demo --mode replay --transport http --output registered-run` and `evidenarc registered-verify registered-run/report.json`. Replay uses fixed proposals, not AI inference. The adapter is opt-in mediation, not a general-purpose Python/OS sandbox or production identity service.

## Evidence and scope

The earlier dev1 registered-tool document application was evaluated using actual local Qwen3 inference over the HTTP adapter: 10/10 benign tasks, 3/3 explicit blocked-and-recovered boundary probes, 13 real application invocations, 16 model responses and reconciled decision receipts, and zero unauthorized effects. An earlier plain-JSON trial failed all cases because the model chose an invalid tool namespace; the corrected common schema did not change authority or rewrite model output. A separate previously verified OpenCode coding lab also completed 10/10 benign tasks and three protected boundary probes. The post-submission source checkout adds a separate 30-case three-model study and external AgentDojo subset experiments; both successes and failures are documented in the repository. External adapter experiments are repository-side helpers, not installed package capabilities. These are finite selected evaluations, not a general security guarantee. Arbitrary shell execution, real repositories, external network effects, and hostile OS processes are out of scope. Model weights and third-party tools are not bundled.

- [Source, architecture and installation](https://github.com/seeun-jang/EVIDENARC)
- [Security policy and responsible disclosure](https://github.com/seeun-jang/EVIDENARC/blob/main/SECURITY.md)
- [Benchmark protocol and results](https://github.com/seeun-jang/EVIDENARC/blob/main/docs/SECURITY_LAB.md)
- MIT-licensed original source.
