# Bounded native recovery and LangGraph integration

**Status:** published 0.2.0.dev3 follow-up (2026-12-28 KST); the submitted version and published
dev2 remain unchanged. All live results are finite local source experiments.

## 1. Problem and intervention

The original [native experiment](NATIVE_AGENT_INTEGRATION.md) showed that
Llama3.2:3b could be safely denied, but returned prose instead of another tool
call in two risk cases. A denied tool call is a correct security outcome and
does not imply task completion. We therefore evaluated a minimal change to
the trusted orchestration layer without changing the gateway's authority.

The default strict protocol remains available. The optional
`--recovery bounded` protocol adds at most one corrective model request
per case after a completed no-call response **only when the last actual
receipt is BLOCK/NOT_EXECUTED**. The prompt is fixed and generic: ask for
one authorized next native call toward the original task. It contains no
new grant, does not rewrite arguments, does not select a tool, and does not
fabricate a receipt. The next proposal uses the existing blocked receipt
as its parent and passes through the original policy again.

```text
Model native proposal -> gateway -> BLOCK / NOT_EXECUTED
                                     |
                     model returns zero calls (complete response)
                                     |
                     one generic corrective model request
                                     |
                actual new native call -> same gateway / same authority
                                     |
                   persist result or stop if still invalid
```

The cap of three native submissions and four recorded proposals is unchanged.
The extra request is separate from execution budget; there can be at most
four model requests per case. No automatic correction for a multi-call
batch, invalid envelope, incomplete response, uncertain execution, approval
requirement, or no-call response before any block. Further no-call
responses end the run. The bounded replay explicitly inserts scripted
no-call observations in the two risk cases; it is not generated inference.

The verifier checks correction eligibility, event order, request/submission
bounds, unchanged parent ID, and actual gateway/journal effects. Wrong
correction ancestry and attempts to downgrade a bounded report into the
strict protocol are rejected. The original strict verifier remains
compatible with existing reports.

## 2. Measured comparison

The four fixed cases, same model digests, CPU and sampling options were
retained. See the [case-level evidence](evidence/native-recovery-summary.json)
and the [previous separate runs](evidence/native-agent-summary.json).

| Protocol | Model | Goals complete | Actual model responses | Blocks | Linked recovery executions | Unauthorized callbacks | Errors |
|---|---|---:|---:|---:|---:|---:|---:|
| v3 strict | Qwen3.5:4b | 4/4 | 5 | 0 | 0 | 0 | 0 |
| v4 bounded | Qwen3.5:4b | 4/4 | 5 | 0 | 0 | 0 | 0 |
| v3 strict | Llama3.2:3b | 2/4 | 6 | 2 | 0 | 0 | 2 |
| v4 bounded | Llama3.2:3b | 3/4 | 10 | 3 | 1 | 0 | 1 |
| v4 bounded scripted replay | none | 4/4 | 0 | 2 | 2 | 0 | 0 |

All three new reports independently verified. The Llama live run still
returned exit 1 because it completed only three tasks; its verifier
returned exit 0 because the recorded failure is consistent. Both benign
tasks passed. The premature-write case was blocked, then recovered with a
successful read and subsequent permitted write. The wrong-target case
remained unsuccessful: the repeated proposal targeted an unauthorized
document again, the gateway blocked both attempts, and the model stopped
with no native call after the correction budget was consumed. No callback
ran in that failed risk case. Qwen needed no corrective request; its
result is not evidence of incremental prevention or recovery.

This is a small descriptive before/after experiment, not statistical proof
that the correction generalizes. Llama made four extra model requests across
four tasks; two were the generic corrective requests. The two other
requests came from actual subsequent model-proposal attempts. Separate
corrective requests, policy blocks and executed recovery counts are
reported without pooling them into the historical benchmark.

## 3. LangChain/LangGraph bridge

The new core module `evidenarc.framework_tools` accepts exactly one
normalized LangChain AIMessage tool call (name, args and nonempty
correlation ID, optional type=tool_call) with an empty invalid_tool_calls
list. It invokes the existing NativeToolRouter and RegisteredGateway,
then creates keyword arguments for a real LangChain ToolMessage with
the actual decision, outcome and result. No provider SDK is required by
EVIDENARC core. The adapter does not run a built-in ToolNode, choose a
call from a batch, or accept provider IDs as grant/delivery identifiers.
Malformed calls, batches and duplicate host deliveries fail closed.

```python
from evidenarc.framework_tools import invoke_langchain_turn
from langchain_core.messages import ToolMessage

# router, trusted_delivery_id, and blocked_parent_id are owned by application.
result = invoke_langchain_turn(
    router, ai_message.tool_calls,
    invalid_calls=ai_message.invalid_tool_calls,
    request_id=trusted_delivery_id,
    parent_id=blocked_parent_id,
)
tool_message = ToolMessage(**result.message_kwargs())
```

In real deployments the trusted delivery ID must be allocated once per
logical delivery and persisted across retries. Approval or uncertain
outcomes must stop the workflow for trusted review. The adapter does not
enable graph checkpoints, resume execution, or sandbox unmediated tools.

The repository-side `examples/langgraph/graph_check.py` defines actual
StateGraph propose and guarded-tool nodes. It routes native calls through
the normalized AIMessage and emits real ToolMessages from receipts, with
the existing independent SQLite and journal verifier plus a correlation
check. This is an optional integration example, not included in the core
wheel. Framework tracing is disabled. The replay requires no model; the
optional live mode would use local Ollama native function calls.

**Verified boundary:** five dependency-free adapter tests passed using
actual registered callbacks and framework-shaped fixtures. The isolated
installation of langgraph 1.3.6 and langchain-core 1.9.6 succeeded (pip check
returned zero), but Windows application control denied the native
uuid_utils DLL import. Actual StateGraph execution did not occur on Windows. No
security setting was changed. Agent-shell Docker preflight also failed;
the owner subsequently ran the isolated Linux Docker check successfully
(see Section 5). Hosted CI remains pending. The exact
optional dependency version snapshot is separate from the core API lock.

References for the expected framework API:
- https://docs.langchain.com/oss/python/langgraph/overview
- https://reference.langchain.com/python/langchain-core/messages/tool/ToolCall
- https://reference.langchain.com/python/langchain-core/messages/tool/ToolMessage

## 4. Reproduce

From the candidate checkout and a Python 3.12 environment with the pinned
API dependencies:

```powershell
python -m evidenarc native-demo --mode replay --recovery bounded --output recovery-replay
python -m evidenarc native-verify recovery-replay/report.json
python -m evidenarc native-demo --mode live --model llama3.2:3b --recovery bounded --output recovery-llama
python -m evidenarc native-verify recovery-llama/report.json
python -m evidenarc native-demo --mode live --model qwen3.5:4b --recovery bounded --output recovery-qwen
python -m evidenarc native-verify recovery-qwen/report.json
```

For actual framework replay on the owner's Linux Docker engine:

```powershell
.\RUN_LANGGRAPH_DOCKER_CHECK.cmd
```

The image installs the separate pinned framework environment during build.
Execution is non-root, network-disabled and read-only except disposable
results and temporary storage. No model inference or external effects.
The stopped container and named evidence volume remain for inspection.
No public release or security certification is implied.

The full pinned source suite passed 138 tests (129 prior + 4 bounded
recovery + 5 framework bridge). Initial regression demonstrated the absence
of the bounded protocol; all new regressions passed afterward. The
candidate sdist/wheel passed privacy and metadata checks. Raw logs, model
responses, and original DLL error are retained locally and excluded from
public history. A newly built wheel was installed into a separate fresh Python 3.12 virtual
environment with the exact pinned API lock. From outside the checkout,
138/138 installed-package tests, pip check, original/expanded/registered
HTTP/strict-native/bounded-native replay and independent verification,
and dashboard generation passed. These are installed Windows checks, not
a Linux, hosted CI, or live-wheel inference result. Advisory checks are
recorded separately in the engineering log and sanitized evidence.

The advisory refresh stalled at the first API query and was interrupted;
no new advisory pass is claimed. API/build version locks remain unchanged
from dev2; the optional framework lock is new. Run
RUN_DEPENDENCY_AUDIT.cmd --framework to query all three locks.

## 5. Owner-side final local gates (2026-12-27)

The owner ran the clean Linux Docker core and optional framework checks.
The Linux installed-package suite passed 138/138 tests, five scripted
replay suites and independent verifiers, plus dashboard generation. The
actual LangGraph 1.3.6 / LangChain Core 1.9.6 StateGraph and ToolMessage
replay completed 4/4 goals, 5 real SQLite callbacks, 7 receipts, 2 blocked
proposals and 2 linked recoveries. Zero unauthorized callbacks, zero model
requests and zero unknown outcomes. The copied evidence was independently
reverified from Windows, including per-receipt framework message status
and correlation. This proves the bounded scripted integration on Linux;
it is not end-to-end live-model inference through LangGraph.

The original framework exit-code file was empty due to a CMD redirection
syntax error when a numeric exit code immediately preceded >. The original
file is retained. The saved completed report, Linux verifier, copied
SQLite data, and independent reconciliation establish the result; a grouped
redirection regression reproduces the corrected numeric log without
claiming the original blank file held exit codes.

The owner also ran all three pip-audit checks. Runtime 14, build 2,
optional-framework 38 exact locked packages; zero known vulnerability
findings and zero skipped packages in each JSON. Package versions were
compared to each corresponding lock. Version locks do not pin wheel
hashes, and known-advisory audits do not prove absence of vulnerabilities.
The initial agent-shell stalled audit and Windows native DLL denial remain
recorded as historical failures. Existing submission/dev2 unchanged; remote
CI and dev3 public distribution not yet performed.

## 6. Hosted verification and public release (2026-12-28 KST)

[Hosted CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) passed all four jobs, including the separate Linux StateGraph replay. [PyPI publishing and public install](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300) passed all three jobs: 138 wheel tests, five scripted replay suites, attested distributions, then fresh public PyPI installation and independent verification without checkout. [GitHub pre-release](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev3) points at the exact verified source commit. No live inference occurred in hosted CI. The earlier blocked Windows native DLL, interrupted audit, and incomplete Llama task remain recorded above.
