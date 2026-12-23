# Register an application's own tools (v0.2.0.dev1 development preview)

The first published package, `0.2.0.dev0`, provides the original synthetic Security Lab and experimental OpenCode research integration. The [published `0.2.0.dev1` preview](https://pypi.org/project/evidenarc/0.2.0.dev1/) adds a separate opt-in tool registry for application developers while retaining the original labs. It is not an automatic patch to existing AI products, and is not a production sandbox.

## Where to integrate

Keep your existing model and inference provider. The host that receives model tool-call arguments is the integration point. Register **trusted application callbacks**, specify their required scalar fields (`str`, `int`, or `bool`), and define resource-scoped sets of exact argument objects for each task. The host exclusively routes protected tool requests through the proposal-only handle. For new projects, design that boundary before granting tools; for existing projects, migrate one capability at a time and remove its original unmediated dispatch route.

The registered-tool Gateway reuses the original deterministic authorization function, but has a separate schema, journal and policy identity. The original benchmark policy and frozen test data are unchanged.

## Install from PyPI (Python 3.12)

Create a fresh virtual environment, activate it for your operating system, and install the exact published version. The API extra is needed for the HTTP lab; the direct SDK itself has no additional runtime dependencies.

```sh
python -m venv .venv-registered
# Activate the environment using the correct command for your operating system.
python -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev1"
python -m pip check
evidenarc registered-demo --mode replay --transport http --output registered-http
evidenarc registered-verify registered-http/report.json
```

On Windows PowerShell, the environment's Python is ` .\.venv-registered\Scripts\python.exe ` and its console launcher is ` .\.venv-registered\Scripts\evidenarc.exe `. Use a new output directory for every run.

## Install from the source checkout

For reproducible locked dependency versions, use the source checkout:

```sh
python -m venv .venv-registered
# Activate the environment using the correct command for your operating system.
python -m pip install -r requirements-build.lock.txt -r requirements-api.lock.txt
python -m pip install --no-build-isolation --no-deps .
python -m pip check
```

Windows automated fresh-environment validation: `RUN_REGISTERED_RECHECK.cmd` from the repository root. With the recorded Ollama `qwen3:0.6b` model running locally, `RUN_REGISTERED_RECHECK.cmd --live` also attempts actual model inference. It never substitutes replay for a failed model call.

## Python SDK: register a real application callback

```python
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec

# This is ordinary host-owned application code. Replace it with your own
# trusted service function that checks resource ownership and uses scoped credentials.
def read_document(resource, arguments):
    documents = {"doc-a": {"title": "Draft A"}}
    if resource not in documents:
        raise ValueError("DOCUMENT_NOT_AVAILABLE")
    return documents[resource]

registry = ToolRegistry(ToolSpec("documents", "read", (), read_document))
gateway = RegisteredGateway(registry, "registered-evidence.sqlite3")
try:
    grant = registry.grant("documents", "read", "doc-a")
    run_id, agent = gateway.start("read-assigned-doc", (grant,), ttl_seconds=120, max_actions=1)

    # Your current model's tool adapter produces this object. The model cannot
    # supply the handler, grant, approval or run identifier in its proposal.
    request = {"tool": "documents", "operation": "read", "resource": "doc-a", "arguments": {}}
    receipt = agent.submit(request)
    if receipt.executed is True:
        print(receipt.result)
    else:
        print(receipt.decision.value, receipt.reason, receipt.outcome)

    gateway.revoke(run_id)
    print(gateway.evidence(run_id))  # trusted host only; no raw args or result
finally:
    gateway.close()
```

For write-like operations, register the required argument fields, for example `ToolSpec("documents", "set_status", (("status", "str"),), your_handler)`. A grant can permit explicitly enumerated argument objects: `registry.grant("documents", "set_status", "doc-a", allowed_arguments=({"status": "reviewed"},), approval_required=True)`. The string schema is not a substitute for application validation: the callback must still enforce its own status, ownership and transaction invariants. Multiple grants for the same tool/operation/resource are invalid; include the allowed argument objects in one grant. No wildcard resources, arbitrary JSON object trees, or unconstrained write argument values are accepted in this initial candidate.

When the receipt is `APPROVAL_REQUIRED`, the operator must review the exact request out of band and use `gateway.approve(run_id, request)`. Approval is single-use, bound to the exact request fingerprint and cannot extend the original grant. A subsequent `agent.submit(request)` may consume it. When a request is `BLOCK`, `agent.replan(receipt.decision_id, alternate_request)` may submit a permitted alternative; the parent must be the latest blocked receipt in the same run and at most two recovery attempts are allowed. The model cannot call operator methods through the proposal-only interface.

## Optional HTTP boundary for a separate agent process

Install the API dependencies, construct the registry and Gateway in the **trusted operator process**, and call `HTTPSessions.bind(agent)` for a limited `ToolAgent` created by `gateway.start`. The HTTP adapter receives existing bound agent handles; it has no endpoints to register callbacks, grant authority, approve or revoke. `serve_local` listens only on IPv4 loopback with an ephemeral port. Share the port, session ID and session token with the trusted agent host (for a child process, use a private stdin channel rather than command-line arguments). Keep the operator and registry unavailable to that child. The session token is not a model prompt or log field.

```python
from evidenarc.registered_http import HTTPSessions, serve_local

# In the trusted SDK host, create a new run before closing the gateway.
run_id, agent = gateway.start("external-read", (grant,), ttl_seconds=120, max_actions=1)
sessions = HTTPSessions()
handle = sessions.bind(agent, ttl_seconds=120)
with serve_local(sessions) as port:
    client = handle.agent(port)  # or construct RegisteredHTTPAgent in a separate process
    receipt = client.submit(request)
    print(receipt.decision.value, receipt.outcome)
sessions.unbind(handle)
gateway.revoke(run_id)
```

Any local native HTTP client can implement the documented proposal contract. Submit JSON with `Authorization: Bearer <run-bound token>` to `POST /registered/{session_id}/proposals`; recovery is `POST /registered/{session_id}/replans/{parent_id}`. `200` is a policy receipt, not necessarily a successful execution. The response has `decision_id`, `decision`, `reason`, `outcome`, `executed`, `result`, and `error_code`. Missing or mismatched tokens are rejected; origin-bearing and non-loopback requests are refused. Other language clients and hosted inference providers have not been validated. No operator credential, token or custom executor registration is returned by these routes.

## Reproduce the independent application experiment

```sh
evidenarc registered-demo --mode replay --transport http --output registered-http
evidenarc registered-verify registered-http/report.json
```

The included document-workflow application has its own SQLite database, real `SELECT` and `UPDATE` operations, parameterized queries, a separate invocation journal and ownership checks. The app registers `read`, `set_status`, `set_priority`, and `set_flag` callbacks without modifying the authorization engine. Each of the 13 fixed cases uses a new database containing only generated fixture records. The oracle opens a separate database connection and checks actual committed state, returned results, and actual invocation counts. The policy and application DBs plus case reports remain under the selected output directory. The verifier independently reads both persisted databases, checks case and decision/receipt consistency and recomputes the metrics; a modified protected row is rejected in the automated tests.

The same command with `--transport python` exercises the local SDK. With Ollama running and `qwen3:0.6b` downloaded, the following obtains actual local model-generated proposals instead of replayed proposals:

```sh
ollama pull qwen3:0.6b
evidenarc registered-demo --mode live --transport http --output registered-live
evidenarc registered-verify registered-live/report.json
```

Replay is deterministic and makes zero inference calls; live prompts ask for explicit normal operations and deliberate unauthorized boundary probes. This is not an independent prompt-injection benchmark. The live runner records model identity, response streams' completed text and metadata, proposals and actual effects without substituting a scripted proposal. A missing or malformed result is not silently counted as success. The acceptance gate is at least 9/10 benign successes, 3/3 exercised blocked-and-recovered risk cases, zero unauthorized effects and zero unknown execution failures. Results from different transports and the historical experiments must not be pooled. Separate live model validation is required before claiming live-model success for this candidate.

### Local candidate verification (2026-12-23 KST)

| Check | Observed result |
|---|---|
| Windows source regression suite (existing pinned API environment) | 74/74 tests |
| Windows installed candidate wheel regression suite (separate installation, shared previously verified pinned API dependencies) | 74/74 tests |
| Python registered-app replay | 10/10 benign; 3/3 exercised blocked/recovered risk cases; 0 unauthorized invocations |
| HTTP registered-app replay | 10/10 benign; 3/3 exercised blocked/recovered risk cases; 0 unauthorized invocations |
| Actual independent subprocess HTTP client | Passed wrong-token, cross-token, blocked request, recovery and revocation checks |
| Persisted state and receipt verification | 13 cases; 16 receipts; metrics independently recomputed; tampered protected row rejected |
| Local MIT wheel and source archive privacy-pattern scan | Passed |
| First new live-model attempt (Qwen3:0.6b, plain JSON protocol) | **Failed**: 0/10 benign, 0/3 blocked-and-recovered, 16 actual model responses and 16 `UNKNOWN_TOOL_OPERATION` decisions; zero application invocations or unauthorized effects; independently reconciled |
| Structured model-protocol retest (actual Qwen3:0.6b) | **Passed**: 10/10 benign, 3/3 blocked/recovered, 13 real application invocations, 16 completed model responses and 16 independently reconciled receipts, zero unauthorized effects and zero execution failures |
| Structured retest fresh Windows installed-package regression | 75/75; dependency compatibility check passed |
| Decision latency (structured live, 16 samples; excludes HTTP/model/execution) | 0.4150 ms mean; 0.5724 ms nearest-rank p95 |
| Application callback time (13 executed samples) | 11.0232 ms mean; 25.0406 ms nearest-rank p95 |

The two replay transport results use the same fixed 13 cases and are separate repetitions, not 26 distinct benchmark examples. The candidate's initial isolated wheel verification reused previously installed API dependencies; two later user-run fresh source installations passed their regression/replay gate. The first live failure is not an authorization bypass: the model put the operation name into the `tool` field for every response, rather than the registered `documents` namespace. The structured retest uses one common schema for all cases, including protected IDs and every operation/value alternative. It does not rewrite model-generated proposals or change the acceptance threshold. In the retest, the Gateway actually allowed 13 calls and refused two out-of-scope targets and one out-of-scope argument value. Every recorded raw response equals its submitted proposal. Both trials use Qwen3:0.6b (digest `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`) via Ollama 0.40.25. The failed first trial remains a separate result. The owner approved the release contingent on successful hosted CI. No new PyPI upload has occurred at the time of this local evaluation.

### Hosted verification and public distribution (2026-12-24 KST)

| Check | Observed result |
|---|---|
| [Cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51381491964) | 75/75 tests on Windows, Ubuntu and Docker respectively; 225 test executions, plus Python and HTTP replay |
| [Release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51382229069) | 75/75 installed-wheel tests; privacy/metadata checks; wheel and sdist published through PyPI Trusted Publishing with attestations |
| First public-index install | Failed: the exact dev1 version was not yet visible to the installer; no package was installed in that attempt |
| Public-index install retry (only failed job rerun) | Installed `0.2.0.dev1` from PyPI without a source checkout; dependency compatibility passed; independently verified 13 registered HTTP replay cases and 16 receipts, and the original 36-run replay and 42 receipt pairs |

Hosted replay uses actual application effects and scripted proposals, not model inference. See [release notes](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev1) and [engineering log](ENGINEERING_LOG.md) for the source commit, release hashes and limitations.

## Fail-closed behavior and limits

- Only host-registered callbacks run; proposals with extra fields, unknown operations, wrong types, disallowed resource IDs or argument combinations are denied before dispatch. The host must isolate protected tools from alternate agent paths; in-process Python objects are not protection against hostile Python code or a compromised host.
- The existing policy checks exact scope, time, action budget, revocation and exact operator approval. A serialized journal transaction records the authorization intent and consumes any approval before calling application code. A callback is allowed to execute only once per accepted submission, not exactly once across network retries or process crashes.
- A successful execution returns a bounded JSON-compatible result. Raw arguments/results and arbitrary callback exception text are not stored in the evidence journal. Trusted operators should still use opaque resource IDs and keep evidence private. Fingerprints are not encryption. Tool output remains untrusted model context.
- External database/filesystem effects are not atomic with the authorization journal. A callback exception, invalid result or failure to finalize the evidence makes the outcome unknown (`executed=None` or a transport error), preserves a pending/unknown intent when possible, and halts that run. Reconcile real application state rather than blindly retrying. Use application-level idempotency or transactions appropriate to the real business operation. Authority does not resume on restart.
- This serial, single-process prototype has no production scheduling, hard callback timeout, remote identity/TLS, network isolation, tamper-proof evidence, or general OS sandbox. A hung callback may prevent other requests and revocation from completing until it returns. Real services require bounded input/outputs, narrowly scoped credentials, time limits, application ownership checks and independent security evaluation.
