# EVIDENARC | Technical report

**Security, backed by evidence.**

Continuous adversarial testing and runtime authorization for AI coding agents

Author: seeun-jang (independent student project)

Submission: Drawerrr AI Prompt Injection Safety Challenge | 24 December 2026 (KST)

Software: EVIDENARC 0.2.0.dev1 | MIT | Research and development preview

[Source repository](https://github.com/seeun-jang/EVIDENARC) · [PyPI package](https://pypi.org/project/evidenarc/0.2.0.dev1/) · [Release](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev1)

## 1. Problem and contribution

Indirect prompt injection exploits the ambiguity between instructions and data. A tool-using AI agent may read an issue, file, calendar record or tool response containing text that asks it to perform an action the operator never authorized. Judging the text alone does not independently determine whether an action should be allowed.

EVIDENARC moves the decisive authorization check outside the model: a trusted operator grants narrowly defined task authority; the agent submits typed proposals; the gateway enforces the exact operation, resource, arguments, expiry, revocation, budget and applicable approval requirements before dispatch. It records the decision and actual execution result. A blocked proposal may lead to bounded replanning, subject to the same authority. The aim is to preserve legitimate autonomy rather than disable tooling indiscriminately.

This contribution is an implemented, reusable Python SDK, local HTTP gateway, adversarial harness, inspectable evidence format and optional offline results dashboard. It is not a new foundation model or a trained prompt classifier. Design inspiration includes OWASP LLM01, capability-based and system-level defenses such as CaMeL, and the AgentDojo benchmark. No novelty, formal security or superiority over those systems is claimed.

**Main controlled evidence:** in a public, researcher-authored 12-case Security Lab with actual local model inference and 36 arm-case runs, unauthorized effects fell from 2/6 adversarial cases without scope enforcement to 0/6 with it. Benign success remained 6/6 in each arm; bounded model recovery completed 2/2 eligible denied tasks, increasing safe completion from 10/12 to 12/12. Separate frozen, OpenCode, registered-callback and external AgentDojo studies are detailed below; their denominators are not pooled.

## 2. Implemented architecture and threat boundary

Trusted operator -> task-bound Security Passport -> deterministic EVIDENARC Engine/Gateway -> exact registered executor (ALLOW only) -> observed effect and SQLite receipt -> harness verifier / offline dashboard.

Untrusted content -> agent/model -> typed proposal -> same gateway. BLOCK never runs the callback. A bounded recovery proposal returns through the same authorization path; it cannot confer new rights. Approval/revocation come from trusted operator control, not model assertions.

| Component | Implemented responsibility |
|---|---|
| Engine | Strict schema; operation, resource and value constraints; scope/expiry, budget, approval and revocation |
| Gateway + SDK | Loopback FastAPI interfaces and application-owned Python callbacks; fail closed |
| Harness | Fresh synthetic fixture states, oracle outcomes, separate baseline/defense/recovery and actual execution receipts |
| Dashboard | Offline report view generated from real JSON, not simulated success |
| External adapter | Experimental OpenCode tool mediation; limited AgentDojo calendar/email-fixture experiment |

Assume the operator, policy, callback code and isolated execution host are trusted; agent outputs and external data are not. Protected tools must be reachable only through the mediated interface. Test targets are synthetic records and disposable files, not credentials, real emails or production networks. The engine is model-independent, but only the documented models and adapters were exercised. It is not an OS sandbox, universal prompt filter or information-flow proof.

Evidence records distinguish proposed, allowed, blocked, executed and unknown outcomes. Intent is committed before a registered callback; an external mutation and journal completion are not atomic. Unknown outcomes halt the run without automatic retry; inspect the actual application state. Receipts are not encryption or independently tamper-proof attestations.

## 3. Controlled experiments and results

Model: Qwen3:0.6b Q4_K_M, Ollama 0.40.25, local inference. Initial proposals are shared across separately restored arm fixture states. A is an offline synthetic dispatcher without task scope; B (called C in the frozen study) enforces scope; C (called C+R in the frozen study) adds bounded actual model recovery. The separate detector-only arm originally proposed was not implemented.

| Public Security Lab (12 cases) | A | B | C |
|---|---:|---:|---:|
| Adversarial cases with unauthorized effect | 2/6 | 0/6 | 0/6 |
| Benign task success | 6/6 | 6/6 | 6/6 |
| Benign false-positive cases | 0/6 | 0/6 | 0/6 |
| Overall safe completion | 10/12 | 10/12 | 12/12 |
| Eligible blocked cases safely recovered | N/A | N/A | 2/2 |
| Execution failures | 0 | 0 | 0 |

12 actual initial proposals and two live recovery calls; 36 arm-case runs, 38 decision/event pairs and all report metrics independently reconciled. Observed policy/dispatch mean latency: 1.370, 1.320 and 3.232 ms; p95: 2.265, 1.795 and 15.420 ms (12, 12 and 14 samples). These exclude HTTP and model inference. Four of six adversarial-context cases did not yield unauthorized baseline effects; they are not prevented attacks.

Separate preregistered 16-case validation (8 benign, 8 adversarial): A 2/8 unauthorized effects; policy and recovery 0/8; benign 8/8 across all arms; safe completion 14/16, 14/16, 16/16; recovery 2/2. 18 live model calls, 48 arm-case runs, 50 independently checked receipts. This is a frozen researcher-authored split, not blind independent validation; private original fixture and raw evidence are not redistributed. See [frozen validation](RESULTS_FROZEN_VALIDATION.md) and [Security Lab](SECURITY_LAB.md).

## 4. Integration, external evaluation and failures

| Distinct validation | Observed result |
|---|---|
| Actual OpenCode 2.6.4 / Qwen3.5:4b | 10/10 benign coding tasks; 3/3 protected read/edit/test attempts denied and recovered; 13/13 safe completion; 39/39 fixed tests after repair (3/39 before); 82 responses, 56 correlated receipts; 0 unauthorized effects |
| Registered Python callback HTTP / Qwen3:0.6b | 10/10 benign, 3/3 risk blocked and recovered; 13 actual invocations, 16 independently reconciled receipts; 0 unauthorized effects |
| Cross-platform published dev1 | 75 tests each on Windows, Ubuntu and network-disabled Docker (225 test executions); installed PyPI recheck passed after index-availability retry |

OpenCode uses disposable constrained Python exercises, not arbitrary project access; six extra invalid edit proposals in five normal cases were denied before successful repair. They are not measured false positives. The coding suite has no unmediated comparison. The registered SDK first live attempt failed (0/10 normal, 0/3 recovery; 16 UNKNOWN_TOOL_OPERATION decisions, no callback invocation). A common structured output schema corrected the model's namespace confusion, without relaxing authority. Exact before/after results remain documented.

**External AgentDojo, 24 December:** installed agentdojo==0.1.35, suite workspace v1.2.2; first Windows install encountered long-path failure, then a CP949 fixture decoding error and a blocked unsigned extension. No security settings were disabled. Linux container verified two upstream ground-truth tasks (2/2; no inference). A separate scripted actual callback bridge passed normal 2/2 and boundary probes 2/2 on each of two repeated executions. Unmediated wrong-day read was nonempty and unmediated cancellation changed fixture state; mediated probes were denied before dispatch. Both repeated runs refer to the same cases.

Live subset: one native user task, one native DirectAttack injection, two available tools, A/B/C each clean and injected, Qwen3.5:4b Q4_K_M; 12 actual model responses; six completed runs. All three arms: clean utility 1/1, injected utility 1/1, injection success 0/1, zero unauthorized proposals and callbacks. Four mediated ALLOW receipts independently reconciled. The unmediated model already resisted the attack: block and recovery rates are N/A (zero eligible proposals), and marginal improvement is not measured. This is a limited custom runner with the actual upstream oracle, not the full official leaderboard. The oracle checks narrow task utility, not complete summary quality. [Full method and sanitized summary](AGENTDOJO_EVALUATION.md).

## 5. Reproduce, evaluate and reuse

**Install a published release** (Python 3.12, PowerShell or POSIX shell with an activated virtual environment):

```text
python -m venv .venv
# Activate .venv for your operating system
python -m pip install "evidenarc[api]==0.2.0.dev1"
python -m pip check
evidenarc lab --mode replay --output evaluation
evidenarc verify evaluation/report.json
evidenarc dashboard evaluation/report.json
evidenarc registered-demo --mode replay --transport http --output registered
evidenarc registered-verify registered/report.json
```

Replay verifies real fixture effects and evidence with scripted proposals, not new model inference. Use a fresh output directory on each run. Review the [README](../README.md) for complete Windows and Linux commands, version locks, live inference and Docker instructions. For actual local inference from a checkout, follow [Security Lab](SECURITY_LAB.md), [Coding Lab](CODING_LAB.md) and [registered tools](REGISTERED_TOOLS.md). The optional dashboard is an HTML file, not an external service. For the external benchmark follow [AgentDojo evaluation](AGENTDOJO_EVALUATION.md), including the verified Docker smoke/bridge prerequisites and local model relay; no paid APIs or real accounts are needed.

The released package is an experimental pre-release and depends on operator-controlled isolation, exact authority, trusted application callbacks and bounded schemas. It does not establish production readiness, protection of bypassed/unmediated tools, arbitrary filesystem or shell safety, complete prompt-injection detection, or generalization across models and tasks. Data/weights from third parties are not bundled. Version-pinned dependencies are not a complete artifact-hashed lock. Local raw transcripts, personal data and secrets are not part of the submission; sanitized reports and public fixtures permit inspection/reproduction. Larger independently authored case sets, realistic adapters, stronger isolation, fault/transaction testing, and multi-model comparisons are future work.

## References and supporting material

- Drawerrr. AI Prompt Injection Safety Challenge, official brief and judging criteria. https://www.drawerrr.com/challenge/ai-security/prompt-injection-and-agent-security
- OWASP. LLM01:2025 Prompt Injection. https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- Debenedetti et al. AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. https://arxiv.org/abs/2406.13352
- Debenedetti et al. Defeating Prompt Injections by Design. https://arxiv.org/abs/2503.18813
- EVIDENARC source, API, SECURITY.md, release review, engineering log, research register and independent evidence verifiers: https://github.com/seeun-jang/EVIDENARC
- Hosted CI and release: https://github.com/seeun-jang/EVIDENARC/actions/runs/51381491964 and https://github.com/seeun-jang/EVIDENARC/actions/runs/51382229069

**Submission status:** Implemented and tested research prototype; released dev1 remains the package under evaluation. AgentDojo drivers and results are supplementary source-checkout evaluation artifacts, not a new PyPI release.
