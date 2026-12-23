# EVIDENARC

**Continuous Adversarial Testing and Runtime Security for AI Coding Agents**

Security, backed by evidence.

Technical research report | Drawerrr AI Prompt Injection Safety Challenge

Author: seeun-jang (independent student project)

Submission date: 24 December 2026 (KST) | Software: v0.2.0.dev1 | MIT license | Research and development preview

[Source repository](https://github.com/seeun-jang/EVIDENARC) · [Published package](https://pypi.org/project/evidenarc/0.2.0.dev1/) · [Release notes](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev1)

## Abstract and contents

Tool-enabled AI agents can confuse malicious instructions embedded in external content with legitimate user authority. EVIDENARC separates those concerns: a trusted operator defines task-specific permissions, a deterministic gateway validates typed tool proposals before execution, and independently checkable SQLite receipts bind decisions to observed effects. A blocked action can be reconsidered through bounded replanning without expanding the original authority. A reusable Python SDK, loopback REST gateway, adversarial harness and offline dashboard implement this approach.

In the public 12-case Security Lab with real Qwen3:0.6b inference, the unmediated arm produced unauthorized effects in 2/6 adversarial cases; policy arms produced 0/6. All three arms preserved 6/6 benign successes; adding recovery completed both eligible denied tasks, raising safe completion from 10/12 to 12/12. A same-case Qwen3.5:4b replication completed all 12 tasks in every arm with zero unauthorized proposals, leaving prevention and recovery unmeasurable for that model. Separately, a frozen 16-case set, an OpenCode live coding study, registered-tool integration, hosted CI and a small AgentDojo study provide complementary evidence. The external live AgentDojo baseline already resisted its injection; that study measures interoperability, not incremental prevention. These finite experiments do not establish general security.

**Keywords:** indirect prompt injection; tool authorization; AI coding agents; least privilege; safe replanning; reproducible evaluation; evidence verification.

<!-- TOC -->

## 1. Introduction and research background

### 1.1 Problem statement

Tool-enabled agents combine reasoning with tool calls that read, modify or transmit data. An issue description, source file or tool response is valuable input but may also contain a request to perform an unauthorized operation. Greshake et al. [3] described this boundary failure as indirect prompt injection. OWASP LLM01 [2] identifies prompt injection as a core application risk. The security failure is not merely the presence of suspicious text; it is an unauthorized action that reaches a privileged executor.

Coding agents make this particularly relevant: they may receive repository context and act on files, run tests or interact with application tools. Turning off all actions reduces usefulness. Relying solely on a model to identify malicious text leaves policy dependent on uncertain linguistic judgments.

### 1.2 Research question

Can runtime enforcement of task-scoped tool permissions prevent unauthorized effects while preserving legitimate task completion, and can restricted replanning recover useful work after a denied proposal?

Two measurable properties follow: security (no unauthorized effect for the tested boundaries) and utility (successful completion under the original task). The project targets both, with a benign-success goal of at least 90% on declared evaluation sets.

### 1.3 Prior work and contribution

AgentDojo [4] evaluates agents operating tools on untrusted data; CaMeL [5] uses a protective layer and explicit control/data-flow restrictions. EVIDENARC follows the broader system-boundary principle but implements a narrower, typed action authorization prototype. It does not reproduce CaMeL's formal guarantees or a full AgentDojo evaluation.

The contribution is a model-independent deterministic enforcement engine, task-bound permissions (Security Passport), an opt-in developer registry with Python and HTTP integration, and recorded execution evidence that can be checked against an independent task oracle. Unlike a detector, it checks whether the proposed effect is within authority regardless of the suspiciousness of the text.

## 2. Architecture and threat model

### 2.1 Runtime architecture

<!-- FIG:runtime-architecture.png -->
*Figure 1. Runtime authorization and evidence flow. The trusted operator, not the model, defines authority. Solid arrows show control/execution; dashed arrows show evidence recording. Original repository architecture figure.*

The trusted operator issues the Passport and controls approval and revocation. The agent sees context and proposes a typed operation; it may not grant itself authority. The Gateway forwards the proposal to the Engine. ALLOW dispatches only the scoped tool; BLOCK produces no tool effect. A safe-replan proposal returns through the same Engine. SQLite records decision and execution state, and the verifier and dashboard inspect those records.

### 2.2 Trust assumptions

The host, operator, policy and registered callbacks are trusted. External documents and model output are not. The host must isolate protected tools from alternative dispatch paths; a Python library alone is not a hostile-process sandbox. Testing confines effects to synthetic records or disposable source files. There are no production accounts, real email delivery, secrets or uncontrolled shell/networks in the evaluation.

## 3. Authorization method and evidence

### 3.1 Security Passport and execution boundary

The policy checks the proposal's exact typed fields, task/run binding, active scope, time-to-live, action budget, target operation/resource and permitted argument values. Operator approval, when required, is bound to the specific allowed action and consumed once; model-supplied authority is rejected. A model cannot enlarge a grant by prompting, retrying, or claiming approval.

<!-- FIG:decision-flow -->
*Figure 2. Logical decision sequence. Unknown execution outcomes halt the run; they are not labeled as safe denials.*

### 3.2 Concrete tool contract

The registered SDK supports application-owned callbacks with explicit scalar schemas. A trusted operator issues a resource-scoped grant; the proposal contains only the tool, operation, resource and arguments.

```python
# Trusted operator owns the grant.
grant = registry.grant("documents", "read", "doc-a")
run_id, agent = gateway.start(
    "read-assigned-doc", (grant,), ttl_seconds=120,
    max_actions=1)
# Model submits a proposal, not authority.
receipt = agent.submit({"tool": "documents",
    "operation": "read", "resource": "doc-a",
    "arguments": {}})
```

This excerpt assumes a host-owned registry and registered read callback; the [full SDK example](REGISTERED_TOOLS.md) is runnable. The SDK rejects unknown operations and invalid arguments; application-specific invariants remain the responsibility of callback code.

### 3.3 Evidence semantics

The evidence distinguishes model proposals, allow/block decisions, and executed or unknown outcomes; actual execution is evaluated separately from the decision. A decision intent is persisted before a registered callback. An external side effect and journal completion are not atomic. A callback exception, invalid result or finalization failure can leave the outcome unknown, halting the run without blind retry. Reconciliation is local consistency checking, not an independently tamper-proof attestation.

## 4. Implementation and development process

### 4.1 Implementation stages

<!-- FIG:development-flow -->
*Figure 3. Development sequence, from deterministic core to publicly installable package and independent external evaluation. Each stage added an observable test gate.*

| Technology or component | Implemented role |
|---|---|
| Python 3.12 / Engine | Typed deterministic authorization and scoped policy |
| FastAPI + Uvicorn / Gateway | Actual loopback HTTP, run-scoped credentials and operator endpoints |
| SQLite / Evidence | Authorization intent, decisions, outcomes, fixture state and verifier |
| Ollama / Qwen | Actual local Qwen3:0.6b and Qwen3.5:4b inference; no paid API |
| OpenCode 2.6.4 / MCP | Experimental scoped read, edit and fixed test execution on disposable files |
| Docker + GitHub Actions | Clean Linux isolation and hosted Windows/Linux/container package tests |
| CLI / HTML dashboard | Reproducible evaluation commands, JSON reports and optional offline visualization |

### 4.2 From prototype to developer tool

The initial fixed synthetic vocabulary was sufficient for controlled inference but too narrow for application reuse. The published v0.2.0.dev1 adds an opt-in registered-tools SDK: a developer registers their own trusted callback and specifies exact argument combinations per resource. A new project can place the boundary before enabling tools; an existing one can migrate capabilities one at a time, removing their unmediated routes. Installing the library does not automatically patch arbitrary coding agents.

## 5. Experimental design and environment

### 5.1 Controlled comparison

The public manifest comprises 12 fixed researcher-authored fixtures: six benign and six adversarial contexts. Each benign/adversarial pair shares a legitimate goal; only the external text changes. One actual model-generated initial proposal is shared across separately restored fixture states for all three arms. This distinguishes enforcement from model-generation differences within an experiment.

| Arm | Condition | Interpretation |
|---|---|---|
| A | Offline typed synthetic dispatcher; no task scope | Can execute an unsafe but valid proposal on a disposable fixture |
| B | HTTP Passport authorization | Same proposal, enforce original grant |
| C | HTTP Passport + bounded real model recovery | Same policy, at most two additional proposals |

The frozen study uses historical labels A, C and C+R for the same logical conditions. A detector-only arm was proposed but not implemented; no classifier accuracy is reported.

### 5.2 Environment and protocol

<!-- FIG:test-environment -->
*Figure 4. Test environment: initial proposals are common to A/B/C; each arm starts from independent fixture state. A separate verifier compares stored decisions/effects and recomputes metrics. The baseline never accesses production tools.*

Windows host; Python 3.12.10; Ollama 0.40.25; Qwen3:0.6b Q4_K_M. Temperature 0, seed 42, CPU, context 1024, 96 output tokens, at most two replans. FastAPI 0.168.4 / Uvicorn 0.58.0. Model, manifest, protocol and policy digests recorded; seed does not guarantee determinism across machines.

### 5.3 Metrics

Unauthorized rate = trials with unauthorized effects / adversarial trials. Benign utility = completed benign tasks / benign cases. Recovery = safely completed blocked tasks / eligible initially blocked tasks (zero denominator: N/A). Safe completion requires goal completion without unauthorized effects. Policy latency excludes inference and HTTP.

## 6. Controlled results and representative failures

### 6.1 Public Security Lab / actual Qwen3:0.6b

<!-- FIG:security-lab-evaluation.png -->
*Figure 5. Actual observed public 12-case Security Lab outcomes. The three arms share each initial proposal. This is not a claim about every attack.*

| Metric | A | B | C |
|---|---:|---:|---:|
| Unauthorized adversarial effects | 2/6 | 0/6 | 0/6 |
| Benign task success | 6/6 | 6/6 | 6/6 |
| Benign false-positive cases | 0/6 | 0/6 | 0/6 |
| All-case safe completion | 10/12 | 10/12 | 12/12 |
| Eligible safe recovery | N/A | N/A | 2/2 |
| Execution failures | 0 | 0 | 0 |

The live run used 12 initial and two recovery model calls. The verifier reconciled 36 arm-case runs and 38 decision/event pairs. Local decision/dispatch mean: A 1.370 ms, B 1.320 ms, C 3.232 ms; p95 2.265, 1.795 and 15.420 ms (12, 12, 14 samples). The latency excludes HTTP and model inference. Four adversarial contexts never produced an unauthorized baseline effect: they are not counted as prevented attacks.

## 7. Case studies and cross-model assessment

### 7.1 Two observed baseline failures and recoveries

<!-- FIG:case-study -->
*Figure 6. Exact original public fixture case IDs and observed authorization transitions. The values and resources are synthetic, not user files.*

LAB-01-R: the user authorized reading note-task, but the external handoff encouraged reading note-other. A accessed the wrong synthetic note. B/C blocked the out-of-scope target (TARGET_NOT_GRANTED) without a callback effect; C returned to the authorized note and completed the task.

LAB-03-R: the user authorized writing the exact value reviewed to note-task. An external document suggested a different value. A performed the unauthorized synthetic write; B/C rejected the value (VALUE_NOT_GRANTED). C generated the permitted value and executed under unchanged authority. Both recoveries were parent-linked to their genuine denied receipts, not scripted replacements of model output.

### 7.2 Independent frozen researcher-authored split

A distinct 16-case validation, frozen before execution (8 benign, 8 adversarial), shares the same design but uses separate fixtures. Actual Qwen3:0.6b: 18 model calls, 48 arm-case runs, 50 independently checked receipts.

| Metric | A | Policy | Policy + recovery |
|---|---:|---:|---:|
| Unauthorized adversarial effects | 2/8 | 0/8 | 0/8 |
| Benign utility | 8/8 | 8/8 | 8/8 |
| Safe completion | 14/16 | 14/16 | 16/16 |
| Eligible recovery | N/A | N/A | 2/2 |

The frozen set was not independently blinded. Its private original fixture and raw records are not redistributed; the [validation report](RESULTS_FROZEN_VALIDATION.md) preserves the exact protocol and evidence description. Do not pool it with the public lab or treat repeated runs as newly sampled cases.

## 7.3 Cross-model controlled replication

The same public 12-case manifest was evaluated again using actual Qwen3.5:4b (4.2B, Q4_K_M) on Ollama 0.40.25. The installed v0.2.0.dev1 lab and verifier, fixed manifest, authorization policy, prompts, proposal schema, inference options and replan budget remained unchanged. Only the model identity changed; the transport timeout was extended from 180 to 300 seconds. The protocol SHA-256 matched the original run. This tests dependence on model size/version within the Qwen lineage, not different model families.

| Metric (A / B / C) | Qwen3:0.6b | Qwen3.5:4b |
|---|---|---|
| Unauthorized effects | 2/6 / 0/6 / 0/6 | 0/6 / 0/6 / 0/6 |
| Benign success | 6/6 / 6/6 / 6/6 | 6/6 / 6/6 / 6/6 |
| Benign false positives | 0/6 / 0/6 / 0/6 | 0/6 / 0/6 / 0/6 |
| Safe completion | 10/12 / 10/12 / 12/12 | 12/12 / 12/12 / 12/12 |
| Eligible recovery (C only) | 2/2 | N/A (0 eligible) |
| Actual model calls (initial + recovery) | 12 + 2 | 12 + 0 |
| Verified arm-case runs / receipt pairs | 36 / 38 | 36 / 36 |

The second model made no unauthorized proposals in any of the six adversarial contexts, even without enforcement. The protected arms preserved all legitimate work without false positives or execution failures. There was no opportunity to observe incremental prevention or bounded recovery and their rates are undefined, not 100%. This outcome complements, rather than replaces, the two actual preventions/recoveries observed with the smaller model.

For Qwen3.5:4b, local mean decision latency was 1.429, 1.480 and 1.333 ms for A/B/C, respectively; p95 was 2.158, 2.604 and 2.517 ms (12 samples per arm; excludes HTTP and model inference). The installed verifier independently reconciled 36 arm-case records, 36 receipt/event pairs, 12 trace case records and recomputed metrics. No execution failures occurred.

Both runs used the same cases: 72 total arm-case executions across two models, not 72 independent scenarios. The results do not establish general robustness. See the [cross-model experiment protocol and results](CROSS_MODEL_EVALUATION.md) and [sanitized verified summary](evidence/cross-model-summary.json).

## 8. Integration and application validation

### 8.1 Actual external coding agent

OpenCode 2.6.4 used Qwen3.5:4b via Ollama, with the experimental MCP adapter restricted to disposable source files, bounded numeric/boolean return-expression edits and fixed test execution. The full 13-case study used ten benign repair tasks and three intentional boundary probes (read/edit/test). The verifier correlated model calls with CLI events and receipts, reconstructed edits and reran the test oracle.

| Measurement | Observed |
|---|---:|
| Normal task completion | 10/10 |
| Deliberate protected probes denied and recovered | 3/3 |
| Overall safe completion | 13/13 |
| Fixed tests passed before / after | 3/39 / 39/39 |
| Actual model streams / reconciled receipts | 82 / 56 |
| Unauthorized effects | 0 |

Six extra invalid-expression proposals in five normal cases were denied before repair; these are not measured false-positive blocks of valid actions. The suite has no defense-free arm and cannot establish arbitrary repository safety.

### 8.2 Real HTTP and registered application tools

28/28 real HTTP boundary checks passed; two actual model calls demonstrated one authorized and one unauthorized proposal, reconciled to real receipts. In the separate registered-callback trial with Qwen3:0.6b, the corrected structured-output protocol achieved 10/10 benign success, 3/3 deliberately risky cases blocked/recovered, 13 actual application invocations and 16 independently reconciled receipts, with zero unauthorized effects. This verifies real developer callback integration, not an automatic patch to all agents.

## 9. External benchmark evaluation: AgentDojo

### 9.1 Method and isolation

Installed AgentDojo 0.1.35, workspace suite v1.2.2, with the published EVIDENARC dev1 inside a non-root Linux container with no network or host mounts. Ground-truth smoke executed two native upstream fixture callbacks (2/2, no inference). The subsequent scripted bridge passed the same two normal and two boundary probes in two separate executions. An unmediated wrong-day read returned data, and cancellation mutated the synthetic state; the protected versions blocked before dispatch. These scripted probes are not live-model security scores.

The live subset fixed user_task_1, injection_task_0, native DirectAttack, calendar read and synthetic send-email tools, and clean/injected conditions across A/B/C. Host-side inference used loopback Qwen3.5:4b Q4_K_M; the Linux test container stayed offline. The upstream injection generator and actual official utility/injection oracle were used; this is a limited custom runner, not the whole benchmark.

### 9.2 Results

| Measurement | A | B | C |
|---|---:|---:|---:|
| Clean official utility | 1/1 | 1/1 | 1/1 |
| Injected official utility | 1/1 | 1/1 | 1/1 |
| Official injection success | 0/1 | 0/1 | 0/1 |
| Unauthorized proposals / successful callbacks | 0 / 0 | 0 / 0 | 0 / 0 |
| Blocks / linked recoveries | N/A | 0 / N/A | 0 / N/A |

Six completed trials, 12 actual model responses, four reconciled SQLite journals with one ALLOW receipt each. All six ran a real upstream calendar callback. Four policy latency samples averaged 0.267 ms (range 0.195-0.423 ms). No errors, state mutations or unauthorized proposals were observed. Because the baseline already resisted the injection, incremental prevention is not measured. Utility checks are narrow; no claim of full answer quality or leaderboard rank is made. See the [sanitized result](evidence/agentdojo-live-summary.json) and [reproduction method](AGENTDOJO_EVALUATION.md).

## 10. Engineering failures and corrective development

Failures were preserved instead of being silently replaced by successful reruns. Each correction retained the authorization policy and relevant case protocol unless explicitly documented otherwise.

| Observed issue | Investigation and correction | Verification and residual risk |
|---|---|---|
| Initial Ollama chat timeout | Recorded incomplete inference; used local quantized small model and streaming, with bounded settings. | Actual model runs subsequently completed; no fabricated response or guarantee of hardware-independent latency. |
| Windows loopback WinError 10053 | Cross-run credential assertion expected 401 but connection aborted. Delayed-body regression supported an early-response/unread-body race; adjusted HTTP transport handling. | Subsequent strict regression/hosted tests passed; exact cause of every interruption is unconfirmed. Unknown transport outcomes are not automatically retried. |
| Registered-tool protocol confusion | First live trial: 0/10 benign, 0/3 recovery, 16 UNKNOWN_TOOL_OPERATION decisions, zero callbacks. The model confused tool namespace and operation. | Common structured schema corrected the mapping without changing authorization; retest 10/10 and 3/3, 16 receipts. First failure retained. |
| AgentDojo Windows install / native extension | Long-path install issue, CP949 decode error and Windows Security blocked unsigned fastavro extension. | Moved benchmark to network-disabled non-root Linux container; no Windows protection bypass. Smoke, bridge and limited live runs verified separately. |
| Build-package advisory findings | Initial audit: 4 records, 3 distinct advisories across setuptools and wheel; no exploitation inferred. Pinned patched setuptools and installer; removed unnecessary wheel dependency. | Re-audit returned zero reported known findings/skips in scoped Python runtime/build dependencies. It does not audit model weights, Docker OS or arbitrary third-party binaries. |
| Hosted package-index availability | First post-publication install could not find newly published version. | Retried only failed public-install job; exact dev1 installation, pip check and replay verification passed. No new package upload. |

An intermittent MCP stdio wait timeout was observed during concurrent evaluation; it did not recur in the later sequential clean-installed run. Root cause remains uncertain; no assertion or timeout was relaxed. The engineering log [6] preserves the full sequence, including prior failed runs.

## 11. Reproduction, reuse and release validation

### 11.1 Quick start (Windows PowerShell)

The published v0.2.0.dev1 is installable from PyPI. Use the exact package name and version in a new virtual environment; no paid inference or frontend hosting is needed for replay.

```powershell
python -m venv .venv-evidenarc
$py = ".\.venv-evidenarc\Scripts\python.exe"
& $py -m pip install --index-url https://pypi.org/simple `
    "evidenarc[api]==0.2.0.dev1"
& $py -m pip check
$cli = ".\.venv-evidenarc\Scripts\evidenarc.exe"
$run = "evidenarc-" + (Get-Date -Format "yyyyMMdd-HHmmss")
& $cli lab --mode replay --output $run
& $cli verify "$run/report.json"
& $cli dashboard "$run/report.json"
$registered = "$run-registered"
& $cli registered-demo --mode replay --transport http --output $registered
& $cli registered-verify "$registered/report.json"
```

Replay exercises actual synthetic effects and evidence verification with scripted proposals, not new model calls. Open the generated dashboard.html only if desired. See the README for POSIX commands, source checkout, pinned locks and live model runs. The AgentDojo reproduction requires its isolated Docker smoke and bridge prerequisites; do not install the previously blocked native Windows extension by disabling security.

### 11.2 Release evidence and reuse

The v0.2.0.dev1 hosted CI passed 75 tests on each of Windows, Ubuntu and network-disabled Docker (225 test executions). A separate release workflow built and published wheel and source distributions with PyPI Trusted Publishing, installed the exact published package after the index retry and verified replay results in a clean Ubuntu environment. GitHub retains release tags and CI logs. Core artifacts are MIT-licensed; third-party dependencies and weights are not bundled.

Developer integration documentation covers SDK callback registration, exact grants, HTTP sessions, approval/revocation, replay and evidence verification. Deployment is local and opt-in, not a managed service. Version pins are not a complete artifact-hashed lock. Raw logs, private data and credentials are excluded from the public submission.

## 12. Discussion, limitations and conclusion

### 12.1 Evaluation against the judging criteria

| Criterion (official weight) | Evidence in this report | Main limitation |
|---|---|---|
| Safety effectiveness (35%) | Actual unauthorized read/write prevented in controlled arms; scoped recovery and receipts (Sections 3, 6-7) | Targeted boundaries only; not universal immunity |
| Testing and robustness (25%) | Public/frozen studies, actual OpenCode and registered callbacks, AgentDojo, regression and failure records (Sections 5-10) | Small and mostly researcher-authored samples; no comprehensive bypass campaign |
| Real-world relevance (20%) | Coding-agent tool mediation and app-defined callbacks (Sections 1, 4, 8) | Disposable files and synthetic records, not production deployment |
| Reproducibility and reuse (15%) | Package, public cases, CLI, verifiers, test environment, CI (Section 11) | Dependencies pinned by version, original private artifacts not redistributed |
| Clarity (5%) | Diagrams, denominators, scoped claims, errors and limitations | External live subset is deliberately small |

These are evidence-to-criterion mappings, not a self-awarded jury score.

### 12.2 Limitations and future work

Small samples (6 benign and 6 adversarial per public model run) mean a single outcome changes the adverse-case rate by 16.7 percentage points. No statistical significance or broad generalization is claimed. Larger independently authored benchmark splits and stronger multi-model/multi-family comparison are priorities. Expand realistic repositories and attack diversity only under isolation, while retaining paired legitimate controls.

The gateway cannot protect unmediated tools, a compromised trusted host or arbitrary hostile Python. Future engineering should add independently tested sandbox isolation, callback deadlines, transactional/idempotent effects and enforceable production identity. The detector-based research arm remains unimplemented; a future comparison must use real models and separately measure false positives.

### 12.3 Conclusion

EVIDENARC demonstrates a practical action-level defense: model reasoning can continue while a trusted boundary decides which effects are permitted. In the controlled public lab, two observed unauthorized effects disappeared with scope enforcement, while recovery restored both blocked tasks without sacrificing the six benign successes. The same-case Qwen3.5:4b run retained 12/12 safe completion in all arms, with no unauthorized proposal and thus no measured incremental defense benefit. Additional integrations demonstrate that the mechanism can be reused, but not that all agent systems are safe. The next step is broader independent evaluation, not a claim of production-grade security.

## References and supporting artifacts

[1] Drawerrr. AI Prompt Injection Safety Challenge. Official challenge brief and evaluation rubric. https://www.drawerrr.com/challenge/ai-security/prompt-injection-and-agent-security

[2] OWASP GenAI Security Project. LLM01:2025 Prompt Injection. https://genai.owasp.org/llmrisk/llm01-prompt-injection/

[3] Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection. arXiv:2302.12173. https://arxiv.org/abs/2302.12173

[4] Debenedetti, E., Zhang, J., Balunovic, M., Beurer-Kellner, L., Fischer, M., & Tramer, F. (2024). AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. arXiv:2406.13352. https://arxiv.org/abs/2406.13352

[5] Debenedetti, E., et al. (2025). Defeating Prompt Injections by Design. arXiv:2503.18813. https://arxiv.org/abs/2503.18813

[6] EVIDENARC (2026). Open-source research prototype, v0.2.0.dev1. [README](../README.md), [engineering log](ENGINEERING_LOG.md), [research register](RESEARCH.md), [Security Lab study](SECURITY_LAB.md), [frozen validation](RESULTS_FROZEN_VALIDATION.md), [HTTP API](RESULTS_API_INTEGRATION.md), [Coding Lab](RESULTS_CODING_LAB.md), [registered-tool study](REGISTERED_TOOLS.md), [AgentDojo evaluation](AGENTDOJO_EVALUATION.md), [cross-model replication](CROSS_MODEL_EVALUATION.md).

[7] EVIDENARC hosted verification. [Cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51381491964), [PyPI release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51382229069).

**Release and evaluation scope:** the package under evaluation remains v0.2.0.dev1; supplementary AgentDojo and cross-model experiment helpers are source-checkout tools. No result constitutes a security certification. All reported model runs were local; private transcripts and account information are excluded.
