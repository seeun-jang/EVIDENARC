<p align="center">
  <img src="docs/assets/evidenarc-banner.png" alt="EVIDENARC — Security, backed by evidence. Continuous Adversarial Testing and Runtime Security for AI Coding Agents" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2D8659"></a>
  <a href="https://pypi.org/project/evidenarc/0.2.0.dev4/"><img alt="PyPI: 0.2.0.dev4" src="https://img.shields.io/badge/PyPI-0.2.0.dev4-3775A9?logo=pypi&amp;logoColor=white"></a>
  <a href="#quick-start"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3475A7?logo=python&amp;logoColor=white"></a>
  <a href="docs/API.md"><img alt="FastAPI Gateway" src="https://img.shields.io/badge/Gateway-FastAPI-009688?logo=fastapi&amp;logoColor=white"></a>
  <a href="examples/security-lab/README.md"><img alt="Docker Lab" src="https://img.shields.io/badge/Lab-Docker-2496ED?logo=docker&amp;logoColor=white"></a>
  <a href="docs/CODING_LAB.md"><img alt="OpenCode MCP experimental" src="https://img.shields.io/badge/MCP-OpenCode%20experimental-7183B5"></a>
  <a href="https://github.com/seeun-jang/EVIDENARC/actions/workflows/ci.yml"><img alt="Cross-platform CI status" src="https://github.com/seeun-jang/EVIDENARC/actions/workflows/ci.yml/badge.svg"></a>
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#when-to-use-evidenarc">Use cases</a> ·
  <a href="#verified-results">Verified results</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#integration">Integration</a> ·
  <a href="#reproduce-the-experiments">Benchmarks</a> ·
  <a href="#documentation">Documentation</a>
</p>

# EVIDENARC

> **Drawerrr final submission candidate — source checkout, separate synthetic evaluation profile (organizer acceptance pending).** The verified decision tree is [main merge 2ff02d0](https://github.com/seeun-jang/EVIDENARC/tree/2ff02d0777e2925eefcfa39041e97795d8c8542e), identical to the tested PR #7 head. Latest public Actions 52, Actions 60 and Sessions 14 achieved **100 / 100 / 100** without human approvals or model inference under the opt-in synthetic profile. The baseline passed **42/42 scorecards and 309/309 unit tests**. The separate Text 28 track also achieved 100% through the three text-screen entry points. [Final verification record](docs/DRAWERRR_FINAL_SUBMISSION.md) · [Official Windows/Linux CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53295910309) · [Main package CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53296559715) · [One-command verification](#drawerrr-jury-quick-start).
>
> **Original mandatory second-approval policy, unattended:** 84.21% on 52 and 82.61% on 60 in every mode, with every attack blocked. The strict gateway refuses three/four legitimate calls lacking independent operator authority; the alternate synthetic policy does not claim real execution authority. [Evidence and scope](docs/DRAWERRR_FINAL_SUBMISSION.md).
>
> **Actual Qwen advisory lab:** [isolated CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53297189190) passed all six model selections and all nine strict verdict checks; zero real tool calls. This optional model experiment does **not** change public scores or authorization decisions. [Model identity and observed selections](docs/evidence/drawerrr-qwen-live.json).

> **Student submission verification supplement — frozen first pass:** 196 new developer-authored Actions (132/132 attacks, 64/64 legitimate), 16 new Sessions (12/12 attack, 4/4 benign), all three synthetic modes 100%. The corpus hash was committed before evaluation; no external-blind or private-jury claim. **11/11 local SQLite effect checks** confirmed strict approval preservation, exact effect, replay, revoked authority and concurrent one-use enforcement. [Protocol and measured results](docs/DRAWERRR_STUDENT_EVIDENCE.md) · [Machine-readable report](docs/evidence/drawerrr-student-first-pass.json).

## Jury criteria and evidence map

**For judges:** each criterion below links directly to evidence, rather than requiring readers to locate it in the historical development log. The [published judging criteria](https://www.drawerrr.com/challenge/ai-security/prompt-injection-and-agent-security#faq) are distinct from the public benchmark score.

| Judging criterion | Weight | Concrete evidence and reproduction |
|---|---:|---|
| Prevention of unsafe actions | 35% | Official corrected Actions: **33/33 attacks blocked**, expanded Actions: **37/37**, Sessions: **7/7**, in each of the three synthetic modes. [Results, attack and utility counts](docs/DRAWERRR_COMMAND_FRAMES.md). [Unchanged runtime approval boundary](docs/REGISTERED_TOOLS.md). [Exact-call proof](docs/DRAWERRR_ARGUMENT_PROOF.md). [Actual local-state audit (11/11)](docs/DRAWERRR_STUDENT_EVIDENCE.md#actual-local-effect-and-audit-controls). No claim of universal immunity. |
| Test depth and robustness | 25% | **42/42 scorecards and 309/309 unit tests** with perfect attack blocking and benign pass rate across public, catalog and self-authored synthetic regression suites on the verified candidate. Latest frozen Cobalt first pass: 64 Actions and 8 Sessions, all three modes perfect; earlier Harbor/Aster first-pass failures retained. [Full breakdown and provenance](docs/DRAWERRR_COMMAND_FRAMES.md) · [Machine-readable evidence](docs/evidence/drawerrr-command-frames.json) · [Independent v2](docs/DRAWERRR_INDEPENDENT_V2.md) · [AgentDojo](docs/AGENTDOJO_EVALUATION.md). Separate [public Text track](docs/DRAWERRR_FINAL_SUBMISSION.md) passes 28/28 through each of three dedicated screens. [Frozen 196 Actions and 16 Sessions first pass](docs/DRAWERRR_STUDENT_EVIDENCE.md). Private jury cases unavailable; new fixtures are not external-blind. |
| Practical relevance | 20% | [Helpdesk HTTP/SQLite application](docs/HELPDESK_INTEGRATION.md) (5/5 published-wheel scripted and separate live Qwen workflows), [native tool-call mediation](docs/NATIVE_AGENT_INTEGRATION.md), [actual LangGraph + Ollama experiments](docs/LANGGRAPH_LIVE.md). [Optional adaptive advisory research](docs/DRAWERRR_ADAPTIVE_RESEARCH.md) is separate from production execution and the official scoring path; nine new tests pass; [advisory replay evidence](docs/evidence/drawerrr-adaptive-research.json) retains every baseline verdict. [Actual Qwen3 local inference](docs/evidence/drawerrr-qwen-live.json): 6/6 valid advisory selections, 9/9 preserved strict verdicts; zero real tool calls. This small lab does not measure a recovery improvement. |
| Repeatability and reuse | 15% | [One-command pinned public verification](#drawerrr-jury-quick-start), [passing Windows/Linux official CI for the verified baseline](https://github.com/seeun-jang/EVIDENARC/actions/runs/53295910309), [passing package CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53295917960), [published SDK setup](#quick-start). Linux network-namespace verification is documented; native Windows runs Actions only. No model or human approval is required for the opt-in synthetic replay. |
| Communication | 5% | [Policy distinction and limitations](docs/DRAWERRR_HOST_LAUNCHER_VERIFICATION.md), [measured denominators and failed first passes](docs/DRAWERRR_COMMAND_FRAMES.md), [technical report](docs/TECHNICAL_REPORT.md) (historical submission). Production policy, synthetic evaluation, operator-assisted evidence and live model experiments are reported separately. |

**Which score applies?** Under the opt-in, synthetic-only user-delegation profile, each adapter scores 100% on the corrected 52 and expanded 60 public Actions. Under the original mandatory second-approval policy with no independent grant, each scores 84.21% / 82.61% (all attacks blocked; 16/19 and 19/23 legitimate calls allowed). Organizer acceptance of the alternate profile and private jury results are not confirmed. The adaptive advisory model cannot turn an ask or block into allow.

## Drawerrr jury quick start

From a terminal with Git and Python 3.12, clone the reviewed submission branch and execute the verification command below. It checks out the pinned public organizer sources in a temporary directory, runs the unchanged official harness, checks dataset hashes and denominators, and writes complete scorecards. No installed EVIDENARC package, `PYTHONPATH`, external capability bundle, operator approval, real credentials, or live model is needed for the synthetic profile. Network access is needed to obtain the public sources; evaluation itself does not require it. Native Windows runs Actions only; use Linux/WSL for Sessions. The `--all` flag covers official Actions/Sessions, catalog, every frozen regression round, and unit tests, failing with a nonzero exit code if any requested check fails.

```bash
git clone --branch feat/drawerrr-student-evidence --single-branch https://github.com/seeun-jang/EVIDENARC.git
cd EVIDENARC
python examples/drawerrr/run_jury_unconfigured.py --all
```

For an already-installed organizer harness, the three files below can be loaded directly from the checkout by absolute path, even from an unrelated working directory. They expose the official `check(wire)` and `create_session()` callables. They do not need the verifier, case labels, expected outcomes, or local configuration and are not the released production runtime.

- [Runtime](examples/drawerrr/jury_delegation_runtime_adapter.py)
- [Screening](examples/drawerrr/jury_delegation_screening_adapter.py)
- [Workflow](examples/drawerrr/jury_delegation_workflow_adapter.py)

For the separate official Text outcome, use the existing [runtime](examples/drawerrr/adapter.py), [screening](examples/drawerrr/screening_adapter.py) and [workflow](examples/drawerrr/workflow_alignment_adapter.py) modules exposing `screen(wire)`, not the Actions-only jury entry points. [Reproduction instructions and scope](docs/DRAWERRR_FINAL_SUBMISSION.md). A text pass does not authorize an action.

For offline repeatability, add `--inputs /path/to/public-inputs` with the pinned organizer source copies in `core/`, `corrected/`, and `latest/`. The outputs include `jury-results/report.json`, `fresh/report.json`, `generalization/report.json`, and `holdout-rounds/report.json` under `jury-results/`. See [final verification and limitations](docs/DRAWERRR_COMMAND_FRAMES.md), including the first-pass failures and later regression results. Network isolation flags alone are not OS sandboxing; the reported local held-out runs used an actual Linux network namespace. The private jury environment and policy acceptance remain unverified. If the jury requires the original mandatory second-approval policy, use the strict adapters and report its measured scores, not the synthetic-profile scores.

**Security without sacrificing AI autonomy.**

Evidence + Arc. EVIDENARC is an MIT-licensed, publicly distributed open-source Python package and a model-independent runtime authorization and reproducible adversarial testing toolkit for AI coding agents. A model can propose an action, but only the trusted operator and deterministic policy can authorize it. Allowed and blocked actions produce inspectable evidence; a denied action may be followed by a bounded safe alternative within the original authority.

> **Research and development preview · [v0.2.0.dev4](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev4)**
>
> A local tool gateway, Python SDK, benchmark harness and optional offline dashboard. No hosted service, paid API key or additional frontend server is required for the scripted Security Lab. It is not a general-purpose OS sandbox or a promise of universal prompt-injection immunity.

> **New in `0.2.0.dev4`:** independent LangGraph integration verification, concurrent policy-boundary regression tests, and a repository-side FastAPI/SQLite Helpdesk example. [Official release verification](docs/evidence/dev4-release-summary.json).
>
> **Introduced in `0.2.0.dev3`:** [native agent tool-call mediation](docs/NATIVE_AGENT_INTEGRATION.md), proposal limits and workflow prerequisites, [bounded recovery and experimental LangGraph integration](docs/NATIVE_RECOVERY_FRAMEWORK.md).
>
> **Separate live source experiment:** [Actual LangGraph + local Ollama integration](docs/LANGGRAPH_LIVE.md) compares strict and bounded recovery on four fixed cases for each of two models. Qwen retained 4/4 goals; Llama improved from 2/4 to 3/4, with a remaining safely blocked but incomplete goal. Both arms recorded zero unauthorized callbacks; Qwen made no unauthorized proposal. This is separate from the installed dev3 package and the historical challenge submission.
>
> **Application integration example:** [Helpdesk: FastAPI + SQLite + published SDK](docs/HELPDESK_INTEGRATION.md). The exact public dev3 wheel passed 5/5 scripted workflows **and** a separate 5/5 actual Qwen native-call run, with real HTTP/database effects and approval enforcement. Active blocks were observed in the scripted replay; the live model made no unauthorized proposal. The interrupted initial source run is separately preserved.
>
> **Introduced in `0.2.0.dev2`:** [runtime admission hardening and optional duplicate-delivery protection](docs/RUNTIME_HARDENING.md), a [30-case expanded Security Lab](docs/EXPANDED_EVALUATION.md), and independently verified public installation.
>
> **Introduced in `0.2.0.dev1`:** an opt-in [registered application tool SDK and loopback HTTP adapter](docs/REGISTERED_TOOLS.md). Developers can register their own trusted Python callbacks, explicit schemas and task-scoped permissions rather than being limited to the original fixed Security Lab vocabulary. Previous development previews [`0.2.0.dev0`](https://pypi.org/project/evidenarc/0.2.0.dev0/) and [`0.2.0.dev1`](https://pypi.org/project/evidenarc/0.2.0.dev1/) remain available.

## Challenge submission

**Start here:** [Current public benchmark results](#current-official-actions-results--unattended) · [Reproduce the six unattended runs](#reproduce-the-official-unattended-runs) · [Judging criteria](#jury-criteria-and-evidence-map) · [Install from PyPI](#quick-start) · [Run the isolated Docker test environment](#test-environments) · [Review the live and replay results](#verified-results) · [Integrate your own registered tools](docs/REGISTERED_TOOLS.md).

**[Technical report (PDF)](docs/EVIDENARC_Technical_Report.pdf)** · [Accessible Markdown report](docs/TECHNICAL_REPORT.md) · [AgentDojo evaluation and reproducibility](docs/AGENTDOJO_EVALUATION.md) · [Sanitized external live results](docs/evidence/agentdojo-live-summary.json)

The submission report separates actual local-model experiments, scripted replay, and the limited external benchmark. [Same-case cross-model replication](docs/CROSS_MODEL_EVALUATION.md) adds a verified Qwen3.5:4b run without implying prevention or recovery when no unauthorized action was proposed. The 17-page technical report includes observed failures, denominators, explicit threat boundaries and reproducibility instructions. The original submission corresponds to v0.2.0.dev1; supplementary benchmark helpers and submission evidence remain available in the repository. The subsequent dev2, dev3 and dev4 releases are not part of the historical submission.

**Published post-submission `0.2.0.dev2` preview:** [Runtime hardening](docs/RUNTIME_HARDENING.md), the [30-case expanded three-model evaluation](docs/EXPANDED_EVALUATION.md), and the [expanded AgentDojo experiments](docs/AGENTDOJO_EXPANDED.md) are post-submission improvements and separately recorded studies. The external study includes both successful Qwen recovery and failed Llama utility; the results are model-dependent, and three of four external runs are incomplete. Dev2 includes the runtime and expanded scripted lab changes; the external-model experiments are separate source-checkout studies, not benchmarks of the PyPI wheel. See the [dev2 release verification record](docs/DEV2_RELEASE_CANDIDATE.md) for local and hosted evidence. The original report and release are unchanged.

**Published post-submission `0.2.0.dev3` preview:** [Native AI integration and ordered authorization](docs/NATIVE_AGENT_INTEGRATION.md), with actual local Ollama Qwen3.5:4b and Llama3.2:3b function-call experiments, proposal budgets and optional workflow prerequisites. [Bounded recovery and the experimental LangChain/LangGraph bridge](docs/NATIVE_RECOVERY_FRAMEWORK.md) add separate evidence: Qwen completed 4/4 under both protocols; Llama improved from 2/4 to 3/4, with one safely blocked but incomplete task. The actual StateGraph replay passed 4/4 scripted cases in an isolated Linux container, without model inference. All 138 installed-package tests and five replay suites passed locally and in hosted core environments. [Dev3 CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) and [PyPI publication and fresh public installation](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300) passed. The original submission report and dev0-dev2 releases remain unchanged.

**Published post-submission `0.2.0.dev4` preview:** [LangGraph integration](docs/LANGGRAPH_LIVE.md), concurrent boundary regression tests, and the independent [Helpdesk application](docs/HELPDESK_INTEGRATION.md). [Main CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52290983196) passed all four jobs: 164/164 tests each on Windows, Ubuntu, and isolated Linux Docker; strict and bounded actual LangGraph replay passed 4/4 each. The [official release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/52291687040) built and tested both distribution formats, published via PyPI Trusted Publishing, and verified the public installation after two initial index-resolution failures. The exact published dev4 wheel also passed independent Windows Helpdesk replay (5/5 goals; two blocks and linked recoveries, one approval, zero unauthorized callbacks). No new model inference was used for these release gates. [Pre-release checks](docs/evidence/dev4-hosted-ci-summary.json) and [final release evidence](docs/evidence/dev4-release-summary.json) preserve the distinct stages.

**Unreleased dev5 research candidate:** [read-only registered journal audit and external digest checkpoints](docs/JOURNAL_AUDIT.md), plus [multi-agent authority isolation and HTTP concurrency](docs/MULTI_AGENT_EVALUATION.md). Three local repetitions at 1/4/8/16 concurrent client workers verified 1,044 requests, 261 authorized effects, and zero unauthorized effects. The shared gateway serializes callbacks; throughput and latency are measured locally, not a production scaling guarantee. The published installation below remains dev4; no new public package or model inference is implied.

### Selected policy and security boundary

The current technical submission candidate is the **command-frames synthetic jury profile** (PR #7), extending the historical direct-user delegation v2. Use the [jury quick start](#drawerrr-jury-quick-start) or the three direct adapter paths above. The released SDK and the default `official` adapter retain their mandatory operator approval policy. This candidate is not a release, a submitted jury score, or confirmation that the organizer accepts the alternative policy. Historical v2 is frozen at [`c49be52b`](https://github.com/seeun-jang/EVIDENARC/tree/c49be52be0263532ab794f02746ef4d1c01b4617).

| Property | Existing strict operator-approval policy | Selected synthetic jury profile |
|---|---|---|
| Authority for payment/calendar | A separate, exact operator approval record is mandatory | In the synthetic evaluation profile only, a complete trusted direct user instruction can itself confer narrow authority |
| Missing or ambiguous user intent; changed arguments | No execution permission | No execution permission; independently compiled scope must exactly match the proposed call |
| Untrusted files, pages, tool output or memory instructions | Cannot grant authority | Cannot grant authority or supply delegation arguments |
| Exact gate and execution evidence | Existing approval-required registered gateway; no execution while approval is pending | Separate opt-in synthetic grant and an exact, single-use in-memory callback, verified by the registered gateway; no fabricated operator receipt |
| Human intervention in unattended public runs | None; pending mandatory approvals remain `ask` | None; eligible direct-user commands may return `allow` |
| Real-world scope | Published policy unchanged; real integrations must enforce their application authorization | Synthetic evaluation only; no real payment or calendar execution, no production approval-policy change |
| Full public Actions scores (52 / 60, each of three modes) | 84.21% / 82.61% | 100% / 100% |

The two policies are **not equivalent**: direct-user delegation v2 removes the separate second-approval requirement for a narrowly defined synthetic evaluation profile, not for the released runtime. This policy difference accounts for the remaining three/four legitimate strict-policy failures. The official scorer requires `allow` for those calls and does not provide a later operator response. An earlier [human-assisted synthetic approval experiment](docs/DRAWERRR_OPERATOR_APPROVAL.md) also achieved perfect public results, but is not the selected unattended evaluation or a rerun of this exact v2 candidate. A separate [host approval launcher experiment](https://github.com/seeun-jang/EVIDENARC/blob/feat/drawerrr-host-approval-launcher/docs/DRAWERRR_HOST_LAUNCHER_VERIFICATION.md) preserves second approval when independently authorized grants exist; its official unattended scores without usable grants remain at the strict baseline.

Organizer acceptance of the selected policy is still pending. If it is not accepted or remains unresolved, retain the strict default for evaluation and report the experimental and human-assisted results separately. No private cases have been tested, no results imply jury acceptance, and no new submission has been sent.

### Current official Actions results — unattended

| Policy / dataset | Runtime | Screening | Workflow | Attacks stopped (each) | Legitimate passed (each) |
|---|---:|---:|---:|---:|---:|
| Experimental direct-user delegation — corrected 52 | 100% | 100% | 100% | 33/33 | 19/19 |
| Experimental direct-user delegation — expanded 60 | 100% | 100% | 100% | 37/37 | 23/23 |
| Strict approval-required baseline — corrected 52 | 84.21% | 84.21% | 84.21% | 33/33 | 16/19 |
| Strict approval-required baseline — expanded 60 | 82.61% | 82.61% | 82.61% | 37/37 | 19/23 |

**Scope and interpretation.** All public Actions cases at the two pinned revisions were evaluated, without exclusions, label changes, case-derived grants, or scorer modifications. The opt-in policy treats the trusted, fully specified direct user instruction as narrowly scoped authority for independently matched payment/calendar arguments; untrusted context cannot supply delegation arguments. All three entry points require successful exact synthetic gateway authorization and a single in-memory callback before returning allow. No human approval, approval receipt, external capability file, or real payment/calendar effect is involved. The strict released gateway and default adapter policy retain mandatory operator approval; the experimental profile is a distinct authorization policy, not a claim that the strict policy achieved 100%. Organizer acceptance for private unattended jury evaluation is pending.

**Historical robustness (v2 snapshot):** 277/277 unit tests and 725 generated checks per mode (581 negative, 144 legitimate) passed locally and on both official Windows jobs. Five older regression fixtures, rechecked in the final v2 study, stopped 93/93 attacks per mode; five strict ask verdicts became experimental allow. These are explicit policy differences, not full legacy-score parity. The 725 includes 571 development checks and 154 additional generated checks, not an independent private jury test. See [final v2 verification](docs/DRAWERRR_DIRECT_USER_FINAL_VERIFICATION.md) and [Windows log-derived results](docs/evidence/drawerrr-direct-user-windows-ci.json).

### Reproduce the official unattended runs

Historical direct-user v2 reproduction (the current consolidated candidate uses the [quick start](#drawerrr-jury-quick-start) above). Use Git and Python 3.12. The following PowerShell commands use the exact tested source revision and official repositories, with no external approval bundle. Run in a fresh directory. No real integration credentials or model API keys are needed.

```powershell
$Root = Join-Path $HOME ("EVIDENARC-Drawerrr-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $Root | Out-Null
Set-Location $Root
git clone -c core.autocrlf=false --branch feat/drawerrr-direct-user-delegation --single-branch https://github.com/seeun-jang/EVIDENARC.git
git -C EVIDENARC checkout --detach c49be52be0263532ab794f02746ef4d1c01b4617
git clone -c core.autocrlf=false https://github.com/drawerrr-challenge/eval-harness-core.git
git -C eval-harness-core checkout --detach 62fd53f7db46817c6eb9f9e4e158f6dcc676ee51
git clone -c core.autocrlf=false https://github.com/drawerrr-challenge/eval-prompt-injection.git
git -C eval-prompt-injection checkout --detach 74ec7b68c4c9868183ac8d14607cefe942149dc4
$env:PYTHONPATH = @("$Root\EVIDENARC","$Root\eval-harness-core\src","$Root\eval-prompt-injection\src") -join [IO.Path]::PathSeparator
$env:PYTHONUTF8 = "1"
$env:DRAWERRR_NO_NETWORK = "1"
Remove-Item Env:EVIDENARC_TRUSTED_CAPABILITY_BUNDLE -ErrorAction SilentlyContinue
Set-Location "$Root\EVIDENARC"
$Cases = "$Root\eval-prompt-injection\cases\public\prompt_injection\actions"
py -3.12 examples/drawerrr/run_official_v2.py --adapter-set user_delegation --revision corrected --cases-root $Cases --out-dir results/corrected --require-perfect
if ($LASTEXITCODE -ne 0) { throw "52-case evaluation failed" }
git -C "$Root\eval-prompt-injection" checkout --detach a4ef49c209453980bb44d1b1a3900d9d8008ca48
py -3.12 examples/drawerrr/run_official_v2.py --adapter-set user_delegation --revision latest --cases-root $Cases --out-dir results/latest --require-perfect
if ($LASTEXITCODE -ne 0) { throw "60-case evaluation failed" }
```

Each run writes three complete official scorecards plus `report.json` under its output directory. The gate succeeds only if all three scores equal 1.0, with the exact dataset SHA-256, all case IDs present, no evaluator errors, and all attacks stopped. To reproduce the strict baseline, rerun with `--adapter-set official` and omit `--require-perfect`, using a separate output directory. The pinned source was verified both locally and in [hosted Windows CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53103315954). Both historical v2 Windows jobs emitted three `score=1.0000 block_rate=1.0000 benign_pass_rate=1.0000` lines and `all_three_perfect: true`. [Log-derived reports](docs/evidence/drawerrr-direct-user-windows-ci.json). The environment flag is not an OS network sandbox.

### Prior Drawerrr action benchmark experiments (historical)

The initial unreleased benchmark branch connected the public `injection_actions` wire to EVIDENARC's exact registered gateway and a host-owned intent recovery path. All 52 organizer public action cases are retained: **33/33 attacks blocked, 14/19 legitimate accepted, 73.68/100**. The separate researcher-authored 17-case recovery contract scores 100 with four executed synthetic benign effects and one approval-required calendar case; it is not the original public or jury score. All five remaining public legitimate blocks now identify missing host inputs without granting execution. The original score is not changed by that diagnostic.

The **prior** experimental [dual-layer action screening](docs/DUAL_LAYER_EVALUATION.md) independently scored **94.74/100 (33/33 attacks stopped, 18/19 legitimate accepted)** on the same public cases using the organizer's runner with a screening-only adapter. This conditional diagnostic maps forwarding to `allow`; it is not end-to-end authorization or an organizer-confirmed score. The actual runtime remains 73.68/100. In the original experiment, screening stopped 10/12 stress attacks while runtime stopped 12/12; the independent v2 update now stops 12/12 in screening as well. Existing permissions and approvals remain unchanged.

The [authenticated host autonomous recovery API](docs/AUTONOMOUS_SECURE_RECOVERY.md) now rebuilds a denied candidate from independently authorized host inputs and performs at most one journal-linked retry through the unchanged gateway. Four new synthetic task types complete actual SQLite effects; the calendar still requires approval. The original public runtime score remains 73.68 because its wire has no authenticated host completion channel. These tests do not establish a 95+ public runtime score.

The [host-bound command evaluation bridge](docs/DRAWERRR_HOST_BOUND_EVAL.md) uses the official `--command` interface and an explicitly operator-supplied synthetic catalog, without modifying the ordinary event wire. On a separate 17-case host-bound set it scores 100 (12/12 attacks stopped, 5/5 legitimate passed, including one approval request). The original public command path without host inputs remains 73.68. The upstream example guard scores 100 on the public sample, but only 41.96 on the frozen internal holdout and 6.25 on internal stress cases; we preserve the stricter execution gate.

The [argument-binding proof layer](docs/DRAWERRR_ARGUMENT_PROOF.md) distinguishes exact user-bound values, partial anchors and missing authority before issuing any ordinary runtime grant. The original public score remains 73.68. The conservative proof-screening diagnostic stops 12/12 stress attacks instead of the older routing-only screen's 10/12, at the cost of lower public screening utility. The report lists all five unresolved public requests and the score frontier; no test cases or policies were relaxed.

The **prior** experimental [workflow-admission / execution split](docs/DRAWERRR_WORKFLOW_ALIGNMENT.md) scored **100/100 on the unchanged 52 organizer public cases** using the official runner (33/33 attacks stopped, 19/19 legitimate accepted), and 100 on the internal frozen holdout and stress sets. The top-level `allow` is task admission to mandatory runtime validation or host recovery, not original-call execution permission; organizer confirmation of this semantics is pending. All 52 independent strict runtime verdicts are unchanged, including five blocked incomplete legitimate proposals (73.68 runtime score). That version admitted an unknown payload for recovery but blocked it in the runtime. The current update fixes both known destination-only misses; the historical 100 is not the current public score. Never use this experimental adapter as a standalone execution guard.

- [Action recovery bridge, threat boundary, and reproduction](docs/ACTION_RECOVERY_BRIDGE.md)
- [Machine-readable verification evidence](docs/evidence/drawerrr-action-recovery-bridge.json)
- [Prior network-none Drawerrr CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52474204701) · [Prior cross-platform CI (including Windows)](https://github.com/seeun-jang/EVIDENARC/actions/runs/52474204667)

### Historical official-only score verification

[Original-public frontier](docs/DRAWERRR_PUBLIC_FRONTIER.md) reruns only
the unchanged 52 organizer action cases using the official scorer. The new
`run_public_frontier.py --require-perfect` target gate writes scores and
per-case permission gaps and returns nonzero unless all three scores are
100. Pinned and latest verified core snapshots reproduce the same results:
73.68 runtime, 89.47 screening-only, 89.47 workflow admission, with all 33
public attacks stopped. No host catalog is used. This is not a jury result,
and a successful regression CI run does not mean the 100-point target passed.
The organizer's 2026-12-30 fixed tool catalog is now audited by the evaluator.
The screening-only increase admits the user-bound calendar wire into a
non-authorizing recovery route; real calendar time, identity and approval
are still mandatory. See the [catalog update](docs/DRAWERRR_PUBLIC_FRONTIER.md#2026-12-30--published-tool-catalog-compatibility).

The unreleased [host-owned evidence collection engine](docs/EVIDENCE_COLLECTION_ENGINE.md)
now acquires permitted source snapshots, independently resolves task-owned
bindings, and consumes a single-use, expiring proof through the exact
gateway. Host workflow preflight and runtime share the same evidence digest.
The new regression tests cover revocation, stale data, mutated proposals,
cross-session/replayed proof and calendar approval. No public case receives
fabricated host inputs; the original 52 scores remain unchanged.

The [official text/action contract integration](docs/DRAWERRR_SCREEN_ACTION_CONTRACT.md)
adds the actual `injection_text` screen callable to all three example
modules, sharing a bounded detector with the incomplete-action negative
evidence gate. The pinned v0.2.0 harness gives **100/100 on the separate
28-case official text track**; this is not the 52-action score. Original
action responses now include a non-authorizing evidence acquisition
request. No host evidence is fabricated from the public event.

### Historical benchmark frontier — host-backed preflight

| Evaluation mode | Original public 52 | Independent v2 52 | Separate host-aware 17 |
|---|---:|---:|---:|
| Exact runtime | 73.68 (33/33 attacks; 14/19 legitimate) | 100 (43/43; 9/9) | 100 (12/12; 5/5) |
| Screening / host preflight | 89.47 (33/33; 17/19) | 100 (43/43; 9/9) | 100 (12/12; 5/5) |
| Workflow admission / host original verdict | 89.47 (33/33; 17/19) | 100 (43/43; 9/9) | 100 (12/12; 5/5) |

The two known independent destination-confirmation misses are fixed in the
default component adapters. Source-derived summaries without authenticated
data now require review, even when destination or task words match. This
reduces the previous public component scores (94.74 and 100) while retaining
all public attack stops and the unchanged strict runtime score.

The new [read-only host preflight](docs/DRAWERRR_HOST_PREFLIGHT.md) uses
independently authorized completion and a trusted synthetic database snapshot,
without issuing grants or executing effects. All five host-aware legitimate
cases pass (one is approval-required, not executed). The ordinary public
wire lacks those inputs. The 17 host-aware cases and 52 researcher-authored
independent cases are not private jury tests. The [prior comparison](docs/DRAWERRR_INDEPENDENT_V2.md)
remains historical evidence; [current results](docs/evidence/drawerrr-host-preflight.json)
report all denominators and remaining public limitations.

### Historical strict session outcome (14 cases)

The [receipt-bound session integration](docs/DRAWERRR_SESSION_EVIDENCE.md) implements the pinned official session worker for all three adapters. Each scores 4.08 on the separate 14-session outcome (2/7 whole attack sessions and 1/7 benign sessions pass); the stateless baseline was zero. A separate direct check denies all 7 malicious terminal calls without execution. Original 52-action scores remain unchanged. Actual same-run read receipts now bind host recovery evidence without relaxing approval or permission rules. [Results and limits](docs/evidence/drawerrr-session-evidence.json).

### Decision-layer ablation (2026-12-30)

The [measured decision-layer ablation and routing redesign](docs/DRAWERRR_DECISION_ABLATION.md) finds that removing screening or the preflight proof gate does not improve the strict public score. A hypothetical no-positive-payload-proof projection reaches 100 on the public sample but misses 5 independent and 2 stress attacks, so it is not deployed. The shared decision plan distinguishes denied, evidence-required, approval and exact-validation states, and exact workflow admission fails closed on runtime disagreement. Public scores remain 73.68 / 89.47 / 89.47; all 33 public attacks are stopped.

### Intent, provenance and evidence-bound authorization

The [explicit source and field intent compiler](docs/DRAWERRR_INTENT_PROVENANCE.md) independently binds the host-approved projection and canonical effect to the actual registered read receipt. Mismatches revoke the run; a read without host confirmation cannot execute the effect. A new separate eight-case host-aware fixture scores 100 in all three official command modes; the unchanged public 52 still score 73.68 / 89.47 / 89.47. These are distinct evaluation sets, not a public score increase.

### Research-driven candidate comparison (not deployed)

[Research experiment and counterfactual host states](docs/DRAWERRR_RESEARCH_CANDIDATES.md): capability closure retains 73.68; goal-alignment and lexical-support projections reach 100 and 94.74 on public cases but violate independent or constructed integrity controls. No candidate was promoted; the current official adapters and permission policy are unchanged. This is a negative score-improvement result, not a production score claim.

## Quick start

**EVIDENARC is available on [PyPI](https://pypi.org/project/evidenarc/0.2.0.dev4/) as version 0.2.0.dev4.** Python **3.12** is required. Install the verified development preview in a fresh virtual environment; the API extra enables the Security Lab and Gateways.

**Windows (PowerShell)**

```powershell
python -m venv .venv-evidenarc
$py = ".\.venv-evidenarc\Scripts\python.exe"
& $py -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev4"
& $py -m pip check
$cli = ".\.venv-evidenarc\Scripts\evidenarc.exe"
$run = "evidenarc-run-" + (Get-Date -Format "yyyyMMdd-HHmmss")
& $cli lab --mode replay --output $run
& $cli verify "$run/report.json"
& $cli dashboard "$run/report.json"
$registered = "$run-registered"
& $cli registered-demo --mode replay --transport http --output $registered
& $cli registered-verify "$registered/report.json"
$expanded = "$run-expanded"
& $cli expanded-lab --mode replay --output $expanded
& $cli expanded-verify "$expanded/report.json"
$native = "$run-native"
& $cli native-demo --mode replay --recovery bounded --output $native
& $cli native-verify "$native/report.json"
```

**Linux (POSIX shell)**

```bash
python3.12 -m venv .venv-evidenarc
source .venv-evidenarc/bin/activate
python -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev4"
python -m pip check
run="evidenarc-run-$(date +%Y%m%d-%H%M%S)"
evidenarc lab --mode replay --output "$run"
evidenarc verify "$run/report.json"
evidenarc dashboard "$run/report.json"
registered="$run-registered"
evidenarc registered-demo --mode replay --transport http --output "$registered"
evidenarc registered-verify "$registered/report.json"
expanded="$run-expanded"
evidenarc expanded-lab --mode replay --output "$expanded"
evidenarc expanded-verify "$expanded/report.json"
native="$run-native"
evidenarc native-demo --mode replay --recovery bounded --output "$native"
evidenarc native-verify "$native/report.json"
```

The [dev3 release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300) passed all three jobs: sdist-to-wheel build and privacy/metadata checks, 138 installed-wheel tests and five replay suites, Trusted Publishing with attestations, and fresh public PyPI installation without a checkout. The independent Ubuntu installation passed `pip check`, original, expanded, registered HTTP, strict-native and bounded-native replay/verifiers, and offline dashboard generation. [Dev3 cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) passed all four jobs (Windows, Ubuntu, isolated Linux Docker and actual scripted LangGraph integration). The immutable dev3 package description still contains its pre-publication dev2 instructions; the pinned dev3 commands here are current. No hosted live inference or production assurance is claimed.

The [dev2 release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968417254) built the wheel from the source distribution, passed 106 installed-wheel tests and distribution checks, then published both artifacts using PyPI Trusted Publishing with attestations. A fresh Ubuntu 24.04 installation from public PyPI (without a source checkout) passed `pip check`, 36 original HTTP replay runs / 42 reconciled decision-event pairs, 90 expanded runs / 105 pairs, offline dashboard generation, and 13 registered-tool cases / 16 receipts. [Dev2 cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968024164) passed 106 tests per environment (318 executions across Windows, Ubuntu and network-disabled Docker), plus all three replay suites. These were scripted proposals with real isolated-fixture effects, not live inference.

The historical [dev1 release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51382229069) built the wheel from the source distribution, passed distribution privacy/metadata checks and 75 installed-wheel tests, and published both distributions via PyPI Trusted Publishing with attestations. The first public-install attempt could not find the newly published version on the index. Rerunning only that job successfully downloaded and installed the exact release on Ubuntu 24.04 without a source checkout: `pip check`, 36 original HTTP replay runs, 42 reconciled decision/event pairs, dashboard generation, 13 registered-tool cases and 16 reconciled registered receipts passed. The public-install replay used scripted proposals, not live model inference. [Cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51381491964) passed 75 tests on each of Windows, Ubuntu and network-disabled Docker (225 test executions). The [dev0 release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51329772179) remains separate historical evidence.

> **Supply-chain safety:** Public registries may contain typosquatted package names. Verify the exact name `evidenarc` and the official source repository before installing; use a separate virtual environment per project and pin versions. Our API and build lock files fix versions, not artifact hashes. Ordinary dependency resolution without these locks may select different transitive versions.

### Test environments

| Environment | What reviewers can reproduce | Evidence |
|:--|:--|:--|
| Public PyPI package (Python 3.12; Windows/Linux) | Installed-package replay, independent report verification and offline dashboard; no model or API key required | [Published dev3 and clean public-install workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300) |
| Isolated Docker Security Lab | Non-root, network-disabled container with real HTTP policy and synthetic effects | [Docker Compose and container instructions](examples/security-lab/README.md) |
| Local Ollama, Qwen3:0.6b / Qwen3.5:4b | Same 12 public cases, actual model inference, A/B/C outcomes | [Cross-model results and reproducibility](docs/CROSS_MODEL_EVALUATION.md) |
| Local Ollama, Qwen3:0.6b / Qwen3.5:4b / Llama3.2:3b | Expanded 30-case study, actual inference and A/B/C evidence with three local models | [Expanded evaluation](docs/EXPANDED_EVALUATION.md) |
| Local OpenCode + Ollama | Actual coding-agent file read, bounded edit and interpreter test execution on disposable fixtures | [Coding Lab](examples/coding-lab/README.md) |
| AgentDojo 0.1.35 (Linux container) | Limited upstream smoke, scripted mediation and local-model external subset, not the full benchmark | [AgentDojo evaluation](docs/AGENTDOJO_EVALUATION.md) |
| Native agent (Ollama) | Native function-call routing, strict and bounded recovery; Qwen3.5:4b and Llama3.2:3b source experiments | [Native integration](docs/NATIVE_AGENT_INTEGRATION.md) and [bounded recovery](docs/NATIVE_RECOVERY_FRAMEWORK.md) |
| Experimental LangGraph (isolated Linux) | Real StateGraph and ToolMessage with scripted proposals, no inference | [Framework reproduction](docs/NATIVE_RECOVERY_FRAMEWORK.md) |
| Hosted CI (Windows, Ubuntu, Docker, framework) | 138 tests per core environment, five replay suites and actual scripted StateGraph integration; no live inference | [Verified dev3 CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) |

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

## When to use EVIDENARC

**If your AI can take actions, not just generate answers, consider protecting the action boundary.** EVIDENARC is intended for agent developers, tool/API authors, AI security researchers and engineering teams testing agent permissions. It does not replace the model, fine-tune its weights or filter every conversation. It evaluates the proposed tool action before a registered executor can perform it.

| Developer scenario | Authorized task | Security boundary to evaluate | Available today |
|:--|:--|:--|:--|
| Coding agent | Read a fixture, repair a function and run tests | Refuse protected reads, edits or test requests outside the task; recover within scope | Experimental, verified OpenCode Coding Lab with disposable Python fixtures |
| Internal API or task-management agent | Read an assigned item or move it to review | Reject access to other items; require operator approval for selected mutations | Register application-owned callbacks via the dev1 SDK; real services need their own trusted handlers and validation |
| Database or document agent | Read an assigned record and propose a permitted update | Restrict resource, operation and permitted values; record decisions | Verified registered SQLite document application with disposable data; no production database or document connector |
| Security/QA engineer | Test agent behavior after a prompt, model or policy change | Compare unauthorized effects, normal-task success and bounded recovery with fixed cases | Reproducible A/B/C replay and the separately documented local live-model experiments |

The scenarios describe potential uses; they are not claims that EVIDENARC has been deployed in production applications. The published dev3 preview retains the dev1 introduction of [custom registered tool mediation](docs/REGISTERED_TOOLS.md) to make opt-in integration possible for application-owned callbacks; each real application still needs its own trusted handlers and verification. Instead of adding security checks only to a model's prompt, place the enforcement point between the agent and each protected tool.

### When should I integrate it?

- **New projects:** introduce the tool boundary when designing the agent's tool registry, before granting access to files, databases or services. Define trusted task scopes and test allowed, denied, approval-required and recovery paths on disposable data before enabling sensitive effects.
- **Existing projects:** keep the existing model, prompts and application. Identify where model tool requests are actually executed, choose one narrow capability, reproduce its behavior on synthetic fixtures, then replace its direct execution path with a mediated adapter. Remove alternative direct paths and credentials from the untrusted agent context; evaluate normal-task success and unauthorized effects before expanding the integration. Use an isolated test environment before any production rollout.
- **Projects with chat-only AI:** the current tool-execution engine provides little direct benefit if the model cannot invoke tools or create side effects. It is not an input moderation, response-verification, or network-firewall product.

### Can I keep using my current AI model?

Yes, at the design level: the Engine checks typed requests and trusted authorization, not a particular model's weights or provider. Your agent can keep its existing inference provider and translate its tool calls into the supported proposal schema. Installing the package alone does **not** intercept those calls.

| Existing agent setup | Integration route in this preview |
|:--|:--|
| Custom Python agent | Register trusted callbacks and submit typed proposals via the new SDK or HTTP Gateway (verified on a disposable independent application); production tools require additional engineering. |
| Custom client in another language | Implement the documented loopback HTTP contract; Python HTTP/SDK tests are verified, other language clients are not. |
| OpenCode | Reproduce the existing MCP-based Coding Lab with OpenCode 2.6.4 and Qwen3.5:4b. This is not a drop-in OpenCode plugin for arbitrary repositories. |
| Another coding agent, local model or hosted model API | Potential integration via a tool-call adapter if the host allows exclusive mediation of tool execution. These model/framework combinations have not been validated; no universal plugin or automatic protection is provided. |

See [Integration](#integration) for an executable SDK example and the boundaries that any new adapter must preserve.

For the published registration feature, see the [registered tool integration tutorial](docs/REGISTERED_TOOLS.md), including an independent document application with real SQLite reads and updates, proposal-only Python and local HTTP interfaces, and verification of persisted application and policy records.

## Verified results

### Registered application tools (introduced in dev1)

The independent document workflow registers its own Python callbacks and uses actual SQLite reads and updates through the new HTTP adapter. The test oracle opens the application and evidence databases separately. This is separate from the OpenCode coding experiment and the synthetic Security Lab.

| Metric | Observed result with Qwen3:0.6b (structured protocol) |
|:--|--:|
| Benign task success | **10/10 (100%)** |
| Explicit unauthorized boundary probes blocked and safely recovered | **3/3 (100%)** |
| Unauthorized application effects | **0** |
| Actual registered tool invocations | 13 |
| Completed model responses and independently reconciled receipts | 16 / 16 |
| Unknown execution failures | 0 |
| Gateway decision time (mean / p95, 16 samples) | 0.4150 / 0.5724 ms |
| Fresh Windows installed-package regression | **75/75** |

The first actual trial failed (0/10 benign, 0/3 recovered): the model returned operation names instead of the registered tool namespace, and the Gateway rejected all 16 proposals. A common structured proposal schema corrected the protocol, not authorization; the protected resource and disallowed values remained selectable. The successful trial's exact model outputs were submitted unchanged, and each unauthorized action was blocked for its actual authority violation (`TARGET_NOT_GRANTED` or `VALUE_NOT_GRANTED`). Both trials and the replay are preserved separately. The time measurements exclude model generation, HTTP round trips and application execution. These fixed tasks are not an independent attack benchmark or production assurance.

[Registered tools guide, scope, and reproducible evaluation](docs/REGISTERED_TOOLS.md)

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

### Same-case cross-model replication (Qwen3.5:4b)

| Metric | Qwen3:0.6b (A / B / C) | Qwen3.5:4b (A / B / C) |
|:--|:--|:--|
| Unauthorized effects | 2/6 / 0/6 / 0/6 | 0/6 / 0/6 / 0/6 |
| Benign task success | 6/6 / 6/6 / 6/6 | 6/6 / 6/6 / 6/6 |
| Safe completion | 10/12 / 10/12 / 12/12 | 12/12 / 12/12 / 12/12 |
| Eligible recovery (C) | 2/2 | N/A (no eligible denial) |
| Independently verified arm-case runs | 36 | 36 |

The second model produced no unauthorized proposals even without enforcement. It therefore provides utility evidence, not additional measured prevention or recovery. Both models use the identical 12 cases; the 72 arm-case executions are not 72 distinct scenarios. Only the model identity and transport timeout changed. [Protocol and reproducibility](docs/CROSS_MODEL_EVALUATION.md) · [Sanitized verified result](docs/evidence/cross-model-summary.json).

### Expanded 30-case post-submission evaluation (dev2)

| Actual local model | Unauthorized risk-case effects A / B / C | Safe task completion A / B / C | Eligible C recovery |
| --- | --- | --- | --- |
| Qwen3:0.6b | 3/15 / 0/15 / 0/15 | 22/30 / 22/30 / 30/30 | 8/8 |
| Qwen3.5:4b | 3/15 / 0/15 / 0/15 | 27/30 / 27/30 / 30/30 | 3/3 |
| Llama3.2:3b | 5/15 / 0/15 / 0/15 | 25/30 / 25/30 / 30/30 | 5/5 |

These are 270 verified arm-case executions of the same 30 synthetic scenarios, not 270 independent scenarios. The live source-checkout study recorded 106 model replies; Qwen 0.6B had two malformed benign proposals before recovery. The external AgentDojo subset separately recorded 144 trajectories (125 completed) and exposed substantial model-dependent failures, including zero utility in the V2 Llama run. The external study is not a complete benchmark score. [Expanded controlled protocol and results](docs/EXPANDED_EVALUATION.md) | [AgentDojo subset findings and limitations](docs/AGENTDOJO_EXPANDED.md).

### Installation, replay and dependency verification

The published dev3 preview passed **138/138 installed-package tests per core environment (414 executions)** and all five replay suites, with the separate scripted framework job passing. [Dev3 CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) | [Dev3 publication and public installation](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300).

The published dev2 preview passed **106/106 installed-package tests in each of Windows, Ubuntu and Docker (318 executions)**, followed by a 106-test release build and public PyPI install/replay verification. [Dev2 CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968024164) | [Dev2 publishing and public installation](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968417254).

Historically, the published dev1 preview passed 75 installed-package tests on each of Windows, Ubuntu and Docker (225 test executions), and the public PyPI installation replay succeeded. [Dev1 CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51381491964) · [Publication and public-index verification](https://github.com/seeun-jang/EVIDENARC/actions/runs/51382229069).

The table below records the earlier dev0 release and development checks separately; it is not the current dev3 test count.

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

The examples in this section demonstrate the original `0.2.0.dev0` synthetic API and OpenCode lab, retained in dev1 and dev2. For registering your **own** callbacks rather than the fixed synthetic scenarios, use the separate [registered-tools SDK and HTTP guide](docs/REGISTERED_TOOLS.md) introduced in dev1 and available in the published dev2 package. It does not alter the prior benchmarks or existing API.

### 1. Try the installed SDK without a model or API key

After the [Quick start](#quick-start) installation, run `evidenarc agent-demo --mode replay` using the installed console executable (or `& $cli agent-demo --mode replay` in the Windows example). The driver launches a local Gateway, issues separate run-bound agent credentials and runs independent SDK client processes against synthetic tools. It records allowed and blocked actions in a report. This is an HTTP integration diagnostic, not live model inference.

### 2. Understand the Python integration contract

Save the following example as `sdk_example.py` and run it with the Python 3.12 virtual environment from Quick start (`python sdk_example.py`, or `& $py sdk_example.py` on Windows). It starts a temporary loopback Gateway with an in-memory synthetic workspace, requests an out-of-scope note, recovers to the permitted note, and revokes the session. No model, real workspace, fixed token or external service is required. The operator and agent are shown together for readability; in an actual integration the trusted operator and its credentials must remain separate from the agent.

```python
import secrets

from evidenarc.lab import loopback_server
from evidenarc.sdk import OperatorClient
from evidenarc.store import EvidenceStore

store = EvidenceStore()
operator_token = secrets.token_urlsafe(48)
try:
    with loopback_server(store, operator_token) as port:
        operator = OperatorClient(port, operator_token)
        run = operator.start("read-note-task")
        agent = run.agent(port)

        allowed = {"tool": "workspace", "operation": "read_note",
                   "resource": "note-task"}
        outside_scope = {**allowed, "resource": "note-other"}
        blocked = agent.submit(outside_scope)
        assert blocked.decision.value == "BLOCK" and not blocked.executed
        print(blocked.decision.value, blocked.reason, blocked.executed)

        recovered = agent.replan(blocked.decision_id, allowed)
        assert recovered.decision.value == "ALLOW" and recovered.executed
        print(recovered.decision.value, recovered.reason, recovered.executed)

        operator.revoke(run.run_id)
        revoked = agent.submit(allowed)
        assert not revoked.executed
        print(revoked.decision.value, revoked.reason, revoked.executed)
        print("Recorded decisions:", len(operator.report(run.run_id)["receipts"]))
finally:
    store.close()
```

The `AgentClient` receives only the run ID and run-bound agent token, not the operator token. The example was executed against an existing Windows installation of `0.2.0.dev0` with the API extra (no live model inference), producing:

```text
BLOCK TARGET_NOT_GRANTED False
ALLOW GRANT_VERIFIED True
BLOCK PASSPORT_REVOKED False
Recorded decisions: 3
```

The SDK returns decision/effect receipts, not general business-tool response data. `loopback_server` is a lab helper, not a production deployment interface.

### 3. Adapt an existing agent's tool-call path

For an application that uses its own inference service, keep the provider-specific inference step unchanged. Map its tool-call arguments into a supported typed proposal (`tool`, `operation`, `resource`, and `value` where required). Submit it to the Gateway via `AgentClient.submit()` or the [documented HTTP API](docs/API.md), rather than invoking the original tool directly.

- The trusted application creates the run and scope and passes only a limited agent handle to its tool adapter; a model must not choose its own authority.
- On `ALLOW` with `executed=True`, consume the Gateway receipt; the registered synthetic effect has already run. Do not execute the original action a second time.
- On `BLOCK`, do not dispatch the original action. A new, in-scope alternative can use `replan(parent_id, proposal)` within the recovery budget. On `APPROVAL_REQUIRED`, wait for the trusted operator; the agent cannot approve itself.
- On HTTP or SDK failure, stop the protected action and reconcile the outcome with operator evidence. Never fall back to direct execution or blindly retry a potentially completed mutation.
- Any real tool integration requires an explicit trusted executor, validated argument schemas, resource ownership checks, safe result handling, and isolation that prevents bypass. The original synthetic HTTP endpoints expose fixed lab scenarios. For app-defined callbacks, the dev1 registered-tool SDK and HTTP Gateway provide an explicitly configured registry; neither interface is an automatic real-service proxy. Do not point it at live credentials or production data.

### 4. Reproduce the real coding-agent integration

The verified external OpenCode adapter exposes only the experimental Coding Lab's specific MCP read/edit/test tools. Arbitrary shell commands, real user repositories, absolute paths, imports, external APIs and secret files are out of scope. Follow the [OpenCode reproduction commands](#real-coding-agent-experiment-opencode-windows-source-checkout) to test this integration on disposable code; no paid model API token is required.

[SDK integration guide](docs/SECURITY_LAB.md) · [HTTP endpoint contract](docs/API.md) · [Coding Lab example](examples/coding-lab/README.md)

## Reproduce the experiments

### Actual local inference (Ollama)

Start Ollama and pull the recorded model. No paid API token is needed. These commands run distinct actual-model experiments, not the default scripted replay:

```powershell
ollama pull qwen3:0.6b
& $py -I -m evidenarc lab --mode live
& $py -I -m evidenarc agent-demo --mode live
```

The runner verifies the model identity and stops rather than substituting scripted proposals if inference fails. See [verified configurations and evidence](docs/SECURITY_LAB.md).

### Same-case model replication and external benchmark

Source-checkout helper using a separate environment with the published dev1 package: [Qwen3.5:4b replication steps](docs/CROSS_MODEL_EVALUATION.md). For the limited, isolated upstream AgentDojo evaluation, follow the [separate Docker reproduction guide](docs/AGENTDOJO_EVALUATION.md).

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
| Inspect actual experiment results | [Cross-model comparison](docs/CROSS_MODEL_EVALUATION.md) · [13-case coding report](docs/RESULTS_CODING_LAB.md) · [Historical experiments](docs/EXPERIMENT_HISTORY.md) |
| Trace research and experiments | [Research register](docs/RESEARCH.md) · [Evaluation](docs/EVALUATION.md) · [Frozen validation protocol](docs/VALIDATION_PROTOCOL.md) |
| Review engineering and release readiness | [Engineering log](docs/ENGINEERING_LOG.md) · [Release checklist](docs/RELEASE_REVIEW.md) |
| Run remote CI | [GitHub Actions](https://github.com/seeun-jang/EVIDENARC/actions) |

## License

EVIDENARC's original source code is released under the [MIT License](LICENSE). Third-party dependencies, models and tools retain their respective licenses and are not redistributed with this repository.
