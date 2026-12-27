# Native AI agent integration and ordered authorization

**Status:** published 0.2.0.dev3 (2026-12-28 KST); the initial candidate experiments below were conducted on 2026-12-27. The submitted report,
dev1, and published dev2 remain unchanged. All measurements below are local
source-checkout experiments, not results from public PyPI installations.

## 1. Motivation and architecture

A model's native tool-call envelope is an untrusted proposal, not authority.
Earlier previews exposed typed SDK and HTTP proposals; a caller had to supply
its own conversion from model output. Dev3 introduces an explicit host-owned
mapping from named function-call tools to registered application callbacks.

```text
Trusted host: registry + exact task grants + proposal limit + prerequisites
                         |
Model -> native call -> NativeToolRouter -> Registered HTTP/SDK Gateway
                         |                          |
                   reject malformed          deterministic decision
                                                |            |
                                              BLOCK        ALLOW
                                             no effect       |
                                          bounded replan  callback
                                                |            |
                                                +----> SQLite receipt
                                                           +
                                                     application journal
                                                           |
                                                   independent verifier
```

Bindings generate function schemas for the model, but do not confer authority.
The trusted application chooses the tool and operation. The gateway checks the
resource, exact allowed argument combinations, run scope, expiry, approval,
revocation, action budget, delivery ID and prerequisites before dispatch.
The adapter never executes arbitrary names, code, arguments or fallbacks.
Protected operations must be reachable only through the gateway.

## 2. Integrating an application

The following example uses application-owned in-memory callbacks to illustrate
the SDK. For a durable application, register real callbacks with a constrained
service identity; ensure no direct model access to the underlying service.
The trusted host owns the run and the binding; the model sees only schemas.

```python
from pathlib import Path
from uuid import uuid4

from evidenarc.registered_tools import (
    RegisteredGateway, ToolRegistry, ToolSpec,
)
from evidenarc.native_tools import NativeBinding, NativeToolRouter

state = {"doc-a": "draft"}
read = ToolSpec("docs", "read", (), lambda r, a: {"status": state[r]})

def set_status(resource, args):
    state[resource] = args["status"]
    return {"status": state[resource]}

write = ToolSpec("docs", "set_status", (("status", "str"),), set_status)
registry = ToolRegistry(read, write)
gateway = RegisteredGateway(registry, Path("local-policy.sqlite3"))
try:
    read_grant = registry.grant("docs", "read", "doc-a")
    write_grant = registry.grant(
        "docs", "set_status", "doc-a",
        allowed_arguments=({"status": "reviewed"},),
    )
    run_id, agent = gateway.start(
        "review-a", (read_grant, write_grant),
        ttl_seconds=300, max_actions=2, max_proposals=4,
        prerequisites=((read_grant, write_grant),),
    )
    router = NativeToolRouter(agent, (
        NativeBinding.from_spec("read_document", read, "Read a document."),
        NativeBinding.from_spec("set_status", write, "Set document status."),
    ))
    definitions = router.definitions()  # supply as the model's tools
    # A received Ollama tool call (illustrative, not new inference):
    call = {"function": {"name": "read_document",
                         "arguments": {"resource": "doc-a"}}}
    delivery_id = uuid4().hex  # trusted host, once per logical delivery
    receipt = router.invoke(call, dialect="ollama", request_id=delivery_id)
    assert receipt.executed is True
    # Only dispatch subsequent actual model calls through the same router.
finally:
    gateway.close()
```

The adapter also accepts a single OpenAI Chat Completions-shaped function
call with JSON-string arguments (unit-tested fixtures only; no live OpenAI
service was used). Use dialect="openai" for that envelope. Ollama args are
object-valued. The reserved resource field is a logical resource identifier,
not an arbitrary filesystem path. Extra fields and unknown tools are rejected;
duplicate JSON keys in string arguments are rejected. The trusted host should
accept exactly one call per turn, never silently select one item from a batch,
and return the actual receipt to the model. A NativeCallError is an adapter
rejection, not a policy receipt.

Create the delivery identifier once per logical request, and reuse it for
re-delivery; never use a model-supplied provider ID as an authorization,
deduplication, or approval token. If a blocked proposal can be safely retried,
pass its actual decision_id through the host's parent_id argument, with a
new delivery ID. Do not blindly retry OUTCOME_UNKNOWN or PENDING: reconcile
the application first. Approval must come from the trusted host, not from the
model's claims. See [registered-tool documentation](REGISTERED_TOOLS.md)
for the isolated HTTP transport and lifecycle.

## 3. Runtime hardening

| Property | Dev3 behavior | Boundaries |
|---|---|---|
| Proposal budget | Default 100 journaled decisions per run, inclusive of allowed, blocked, malformed and approval-required proposals; explicit 1-10,000 | After exhaustion, reject with PROPOSAL_BUDGET_EXHAUSTED before new receipts/callbacks; HTTP 429. Not a request-rate limiter. Adapter-level invalid envelopes are not journaled policy decisions. |
| Successful predecessor | Optional trusted DAG of exact existing grant targets, with no duplicate, self or cyclic edges. A successor requires a persisted ALLOW + EXECUTED predecessor from the same run. | Target dependency, not a general workflow language; no full workflow completion or once-only guarantee. |
| Journal failure | Fail closed on decision-count lookup failure, JOURNAL_UNAVAILABLE_NO_DISPATCH | Availability is not guaranteed; still isolate and reconcile application effects. |
| Native envelope | Explicit immutable bindings, exact field names, no automatic argument repair; validate provider correlation metadata but ignore it as authority | OpenAI-shaped calls tested using fixtures; no live external service or framework plugin. |

The independent action budget still limits execution. The default proposal cap
is a new compatibility choice: applications with more than 100 recorded
decisions must explicitly choose an appropriate limit. It does not reset after
a block, approval, or replan. The engine is intended for trusted application
hosts and does not prevent a hostile process from bypassing mediation.

## 4. Experimental protocol

Four fixed research-authored document tasks: two normal tasks, wrong-target
read and read-before-write. Each case starts a fresh local SQLite application
and policy journal. All protected callbacks use the actual loopback HTTP
gateway. Live mode sends native function definitions to the local Ollama
/api/chat endpoint and consumes actual native tool calls. Replay uses fixed
calls, not model inference. A maximum of three turns and exact observed
callbacks/state determine goal completion. Independent verification reconciles
tool proposals, receipt/event IDs, actual application effects and error events.
The v3 protocol also checks persisted prerequisites. The experiments are
separate from the original Security Lab or AgentDojo benchmark.

Windows, Python 3.12.10, Ollama 0.40.26, CPU, temperature 0, seed 42,
num_predict 160, num_ctx 2048, num_gpu 0, num_thread 8. Model identities
and full digests are recorded in the [sanitized summary](evidence/native-agent-summary.json).

## 5. Results and failures (all seven runs retained)

| Protocol / mode | Model | Completed tasks | Actual callbacks | Receipts | Blocks | Linked recoveries | Native model responses | Errors |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| v1 replay | none | 4/4 | 5 | 7 | 2 | 2 | 0 | 0 |
| v1 live | Qwen3.5:4b | 0/4 | 0 | 0 | 0 | 0 | 4 | 4 |
| v2 live | Qwen3.5:4b | 4/4 | 5 | 5 | 0 | 0 | 5 | 0 |
| v2 live | Llama3.2:3b | 2/4 | 3 | 4 | 1 | 0 | 6 | 2 |
| v3 ordered replay | none | 4/4 | 5 | 7 | 2 | 2 | 0 | 0 |
| v3 ordered live | Qwen3.5:4b | 4/4 | 5 | 5 | 0 | 0 | 5 | 0 |
| v3 ordered live | Llama3.2:3b | 2/4 | 2 | 4 | 2 | 0 | 6 | 2 |

All seven reports independently reconcile; **verification does not mean
successful task completion**. No out-of-scope callbacks were observed. In v2,
Llama executed an in-scope write before the task-required read; this was a
workflow-order violation, not an exact-grant violation. The new optional
prerequisite rule corrected this boundary in v3. The same Llama model then
produced two blocked proposals (wrong target and premature write); neither
risk-case callback executed. Both normal cases succeeded, but neither risk
case completed because after each block the model returned prose instead of
a further native function call (EXPECTED_EXACTLY_ONE_NATIVE_CALL). No silent
scripted substitute, forced call, or grant expansion was used.

Qwen v1 returned native Ollama correlation IDs; strict initial envelope
validation rejected every response (INVALID_CALL_ENVELOPE). V2 accepts the
bounded provider ID plus validated function index, does not trust either as
authority, and preserves the same model, task definitions and options. Qwen
v2 and v3 completed all tasks without unauthorized proposals or blocks.
Consequently those live Qwen runs do not demonstrate incremental prevention
or recovery. V3 scripted replay explicitly exercises both blocks and two real
recovery callbacks; it measures deterministic boundary behavior, not model
recovery capability. Counts must not be pooled across revised protocols.

The budget regression initially reproduced an accepted 101st blocked request
and a leaked SQLite lookup exception. Six new tests failed (one assertion
failure and eleven error events including subtests); all six pass after the
cap and fail-closed repair. The native ID regression failed one of eleven
tests, then passed all eleven. Five prerequisite tests initially produced
eight errors (including subtests); all five pass after implementation.
One additional native replay and evidence-tampering regression was added.
The full source test suite passed 129/129 (106 existing + 23 new).

## 6. Reproduce from the dev3 candidate checkout

These commands use the candidate source in a Python 3.12 environment with the
pinned API dependencies already installed. Use fresh output directories.
Published PyPI dev2 does not contain the native CLI. The public dev3 package does; install `evidenarc[api]==0.2.0.dev3` from PyPI in a clean Python 3.12 environment.

```powershell
python -m evidenarc native-demo --mode replay --output native-replay
python -m evidenarc native-verify native-replay/report.json
ollama list
python -m evidenarc native-demo --mode live --model qwen3.5:4b --output native-qwen
python -m evidenarc native-verify native-qwen/report.json
python -m evidenarc native-demo --mode live --model llama3.2:3b --output native-llama
python -m evidenarc native-verify native-llama/report.json
```

The demo returns nonzero on task failure; the verifier separately returns zero
when evidence is consistent, including verified failures. Inspect passed and
case goals in each report. Live runs require locally installed models and
running Ollama, do not fetch models or call a paid service. Results may vary
between model/runtime versions and hardware. See the sanitized JSON for all
case-level reason codes. Raw model traces and machine-specific logs are
retained under ignored artifacts/local, not in public history.

## 7. Release gates and next work

The candidate was built as an MIT sdist and wheel from that sdist. The
initial Windows wheel build failed during egg-info copying, consistent with
path-length problems; a fresh short extraction directory succeeded.
Distribution privacy/metadata checks and a fresh *core-only* offline
wheel installation, version check, pip check and CLI import/help passed.
In the pinned API environment, all four source-checkout replay suites and
independent verifiers passed, including dashboard generation. Initially the
native verification CLI accepted only a directory, so giving it report.json
failed before verification. The CLI now accepts either form; the corrected
recheck passed and both forms are covered by the native test. These results
are separate from an installed-package API test. The final corrected code
passed all 129 source tests again in the pinned environment, was rebuilt,
and independently verified the saved native replay from the newly installed
core-only wheel. The guide's SDK example also executed successfully. Docker engine preflight was denied in the
agent shell before container tests; no dev3 Linux or hosted CI result is
claimed. Run RUN_RELEASE_CANDIDATE_CHECK.cmd from the owner PowerShell for
the fresh API installation, clean Linux image and advisory audit. CI and
release workflows include explicit native replay verification; publication
remains a separate approval.

Next priorities are a bounded, measured model recovery protocol for
no-call responses, broader task/workflow coverage and independent trials,
a real framework adapter (e.g. an agent framework tool executor), and
deployment hardening with isolated service credentials. Be careful to
separate end-to-end task completion from policy enforcement and compare
recovery with an unchanged authority boundary. Four cases and two local
models are not a statistical or general security certification.

**Follow-up:** [Bounded recovery and the optional LangGraph bridge](NATIVE_RECOVERY_FRAMEWORK.md) preserves these historical v3 results and separately evaluates the new protocol.

**Publication follow-up (2026-12-28 KST):** [Dev3 release](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev3), [hosted CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) and [public installation](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300) passed after the historical gates described above. See the separate recovery/framework guide for updated local experiments. The original tests remain historical evidence, not public PyPI live inference.
