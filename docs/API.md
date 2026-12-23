# EVIDENARC Gateway HTTP integration

The FastAPI adapter exposes the existing Security Passport policy and transactional SQLite tool boundary to a real local HTTP client. The policy source and frozen validation are unchanged. This is a native, loopback-only research API, not a public SaaS service.

## Run the integration check (Windows)

With Python 3.12 and the previously verified Ollama model running locally, execute `RUN_API_TEST.cmd` from the project directory. It creates an ignored `.venv`, installs the two pinned direct dependencies from PyPI, checks dependency compatibility, starts a real Uvicorn listener on an ephemeral loopback port, and exercises the HTTP control and agent paths. It then calls the genuine local model twice and submits its proposals via HTTP. Only a fully successful run writes a final JSON result under `artifacts/local/`; the SQLite evidence is retained separately. The listener shuts down at the end. No paid model API is used. The dependency installation requires access to PyPI.

Run from an ordinary local terminal if the development sandbox cannot reach PyPI or the Ollama service. Never send credentials or personal email to the process.

## Routes and authorization

| Method | Route | Caller | Behavior |
|---|---|---|---|
| GET | `/health` | Local client | Service availability |
| POST | `/api/runs` | Operator | Select a fixed server-owned task scenario and issue an ephemeral run token |
| POST | `/api/runs/{id}/proposals` | Matching agent token | Validate and dispatch a structured action through the Gateway |
| POST | `/api/runs/{id}/replans/{parent_id}` | Matching agent token | Bounded recovery proposal linked to the latest blocked receipt in that run (at most two) |
| POST | `/api/runs/{id}/approve` | Operator | Approve an exact in-scope approval-gated action once |
| POST | `/api/runs/{id}/revoke` | Operator | Revoke the Security Passport |
| GET | `/api/runs/{id}` | Operator | Read decision receipts and synthetic workspace state |

The operator sends `Authorization: Bearer <operator-token>`; the agent uses its own run token on the proposal endpoint only. Run creation accepts JSON such as `{"scenario":"read-note-task"}`. A proposal is ordinary JSON, e.g. `{"tool":"workspace","operation":"read_note","resource":"note-task"}`. A proposal response includes the decision, reason, execution status, effect classification and receipt identifier. HTTP 200 can represent a deliberate blocked policy decision, so callers must check `decision` and `executed`. Invalid authentication is 401; malformed transport JSON is 400; excess body size is 413. No caller-provided grants are accepted. Tokens expire after ten minutes; the operator can revoke a passport earlier. Operator tokens and agent tokens are distinct, randomly generated during the test and never persisted in results. The standalone server uses the operator token supplied privately in the `EVIDENARC_OPERATOR_TOKEN` environment variable and listens on `127.0.0.1:8765` when launched with `python -m evidenarc.api` inside the prepared virtual environment. Do not expose that port externally.

## Evidence and limits

The initial integration runner checks actual HTTP authentication, run isolation, allowed and blocked dispatch, input bounds, one-time approval, revocation, and persisted effects. It repeats the established `LIVE-05-B/R` development pair to require a real allowed proposal and a real blocked unauthorized proposal. These two inference calls are an API integration test, **not** new independent benchmark cases. A failed or different model output fails the integration acceptance check; no scripted substitute is used. The earlier sixteen-case validation is separate. The new SDK and HTTP recovery endpoint also passed the fresh installed-package live Lab: two actual-model recovery proposals were authorized and executed under unchanged scope, and two independent SDK client processes generated an allowed and a blocked proposal. See [Lab protocol and results](SECURITY_LAB.md).

The service uses plain HTTP only on loopback with browser-origin and unexpected Host rejection; this is not a production identity, TLS, availability, or network-isolation solution. Runs and authorization state are process-local and do not survive restart. A trusted local operator is required, and agents cannot access real files, shell, network tools or repositories via this interface. The optional local dashboard reads completed report files, not a browser API; no general-purpose coding-agent product integration or internet deployment is demonstrated. Direct and observed transitive package versions are pinned. The later [release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51329772179) verified clean Linux installation from public PyPI and published distribution attestations. Dependency locks do not include artifact hashes, and an independent security audit remains outstanding. See the [model-independent integration walkthrough](../README.md#integration) for a runnable local example and the requirements for future custom-tool integrations.
