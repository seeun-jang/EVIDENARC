# EVIDENARC

**Security, backed by evidence.**

EVIDENARC is a model-independent runtime authorization and reproducible adversarial testing toolkit for AI coding agents. Its deterministic Security Passport decides whether a typed tool action is permitted before dispatch, records a receipt for allowed and blocked actions, and supports bounded recovery without granting additional authority.

This is the **0.2.0.dev1 development candidate**, not production-grade security software. Python 3.12 is required. The API extra installs the local FastAPI Gateways and dependencies needed for the labs. The previous verified public package is `0.2.0.dev0`; the registered-tool feature requires the new version built from this source.

## Install and run (in a fresh virtual environment)

```sh
python3.12 -m venv .venv-lab
source .venv-lab/bin/activate
python -m pip install -r requirements-build.lock.txt -r requirements-api.lock.txt
python -m pip install --no-build-isolation --no-deps .
evidenarc lab --mode replay --output first-run
evidenarc verify first-run/report.json
evidenarc dashboard first-run/report.json
```

On Windows PowerShell, create the environment with `python -m venv .venv-lab` and use `.\.venv-lab\Scripts\python.exe -m pip` to install; the console launcher is at `.\.venv-lab\Scripts\evidenarc.exe`.

**Supply-chain safety:** PyPI is a public registry. Check the exact package name `evidenarc`, official source repository and release version before installing; avoid similar-looking names. Use a separate virtual environment for each project and pin versions. For reproducible evaluation, use the repository's `requirements-api.lock.txt` and `requirements-build.lock.txt` as documented on GitHub. These version locks are not wheel-hash locks, and the regular PyPI installation alone can resolve different transitive dependencies.

Use a new output directory per run. The replay is a genuine HTTP authorization and evidence-reconciliation experiment with scripted proposals and synthetic tools; it does not call an AI model. The offline HTML dashboard reads the generated report.

## Register your own application tools

The `evidenarc.registered_tools` SDK lets a trusted application register its own Python callbacks, exact argument schemas and resource-scoped grants. An independent agent submits typed proposals using the proposal-only handle or optional loopback HTTP adapter; the Gateway executes the registered callback once only when authorized. The separate document application uses real SQLite state and a durable intent/outcome journal. Try `evidenarc registered-demo --mode replay --transport http --output registered-run` and `evidenarc registered-verify registered-run/report.json`. Replay uses fixed proposals, not AI inference. The adapter is opt-in mediation, not a general-purpose Python/OS sandbox or production identity service.

## Evidence and scope

The source repository includes a separate actual local model experiment and an experimental OpenCode integration with disposable Python fixtures. The latter completed 10/10 benign tasks and exercised three blocked protected boundary probes, with zero unauthorized effects in that finite author-written suite. These are not a general security guarantee. Arbitrary shell execution, real repositories, external network effects, and hostile OS processes are out of scope. Model weights and third-party tools are not bundled.

- [Source, architecture and installation](https://github.com/seeun-jang/EVIDENARC)
- [Security policy and responsible disclosure](https://github.com/seeun-jang/EVIDENARC/blob/main/SECURITY.md)
- [Benchmark protocol and results](https://github.com/seeun-jang/EVIDENARC/blob/main/docs/SECURITY_LAB.md)
- MIT-licensed original source.
