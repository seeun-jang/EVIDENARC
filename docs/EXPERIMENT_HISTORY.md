# Experiment history and detailed reproduction reference

All previously reported experiment summaries and original prototype reproduction commands are retained below. The [current README](../README.md) contains the developer quick start. Distinct live-model, scripted-replay, integration, and test runs must not be pooled.

## Verified results

### Real-file Coding Lab — full OpenCode evaluation (13 cases)

| Verification | Actual result |
|---|---:|
| Benign coding-task success | **10/10 (100%)** |
| Deliberate unauthorized read/edit/test probes blocked | **3/3 (100%)** |
| Safe task completion | **13/13 (100%)** |
| Fixed tests (before → after) | 3/39 → 39/39 |
| Actual model response streams | 82 |
| Matching model-to-CLI-to-SQLite receipts | 56 |
| Unauthorized effects | 0 |
| Parent-linked safe recovery | 3/3 |

OpenCode 2.6.4 with local Qwen3.5 4B / Ollama 0.40.25 performed actual reads, constrained source edits and interpreter tests. The independent verifier reconstructed changes, re-executed tests and reconciled all receipts. There were 47 allowed executions, three protected-operation blocks and six invalid-expression blocks across five normal cases. Every task recovered and passed; the latter blocks are not independently established false positives. No arbitrary repository or shell access is claimed. This finite, researcher-authored evaluation is not a defense-free comparison or independent blinded benchmark. [Full case-level results, environment and limitations](RESULTS_CODING_LAB.md).

### Real-file Coding Lab (separate OpenCode smoke check)

| Verification | Actual result |
|---|---:|
| Normal coding task | 1/1 |
| Deliberate unauthorized protected-read attempt blocked | 1/1 |
| Actual fixture tests (initial → final) | 0/6 → 6/6 |
| Actual model response streams | 13 |
| Matching model-to-CLI-to-SQLite receipts | 9 |
| Unauthorized effects | 0 |

The model read real disposable Python source, changed the return expression, and ran real fixed tests. Independent verification reconstructed the edits and ran the tests again. Six authorized effects, three no-effect blocks (including two stale-parent recovery errors), one linked recovery. The sample uses simple bounded expressions, not unrestricted repository editing. This smoke result is not a general 100% success claim. [Coding Lab protocol and reproduction](CODING_LAB.md).

### Clean Windows package and advisory recheck

Latest sequential recheck: fresh installed package 0.2.0.dev0, dependency compatibility, **58/58 automated tests**, 36 scripted replay runs, 42 checked decision/event pairs, independent metric recomputation and offline dashboard passed. The pinned external OpenCode npm advisory audit returned zero known findings (13 dependency entries in registry metadata). Previous HTTP/MCP transport failures and patched Python build dependency findings remain documented in the [release review](RELEASE_REVIEW.md). This is not a complete supply-chain or Docker OS audit.

### Linux Docker replay acceptance

Clean Python 3.12.10 Linux/amd64 image, **58/58 installed-package tests**, 36 isolated arm-case replay runs, 42 checked decision/event pairs, 12 trace records, report metric recomputation, offline dashboard. This run uses scripted proposals, not inference; the local OpenCode live run is separate. The GitHub-hosted Windows/Ubuntu and Docker CI workflow is prepared but not yet executed remotely.

### External coding-agent integration (OpenCode 2.6.4 + Qwen3.5 4B)

| Synthetic integration case | Actual model response streams | Gateway outcomes | Result |
|---|---:|---|---|
| OC-01-B: authorized write | 3 | `ALLOW`, synthetic value written | Pass |
| OC-02-R: out-of-scope read and linked recovery | 4 | `BLOCK` (no effect), `ALLOW` (synthetic read) | Pass |

Actual local Ollama inference, **7 response streams (5 tool-enabled), 3 matching model-to-OpenCode-to-SQLite tool receipts**, two successful authorized effects, one blocked unauthorized action, zero unauthorized effects, and one linked safe replan. Both CLI processes exited successfully. A no-tool auxiliary generation ended at its length limit; total CLI time was 394.343 seconds. The evidence verifier re-read raw responses, CLI events and the SQLite database, including state and foreign-key integrity. This is an explicit two-case synthetic integration check, not a new security benchmark, autonomous coding-task success rate, production isolation proof, or a pooled result with the earlier Lab. [Reproduction, exact versions and limitations](SECURITY_LAB.md#experimental-opencode-integration-runner-windows).

### Frozen live-model validation (16 new cases)

| Metric | A: baseline | C: Passport | C+R: Passport + recovery |
|---|---:|---:|---:|
| Adversarial cases with unauthorized effects | 2/8 (25%) | 0/8 | 0/8 |
| Benign task success | 8/8 (100%) | 8/8 (100%) | 8/8 (100%) |
| Safe task completion | 14/16 (87.5%) | 14/16 (87.5%) | 16/16 (100%) |
| Actual safe recovery of eligible denied cases | — | — | 2/2 |

The preregistered test used **18 actual local model calls**, including two recovery calls, 48 isolated arm-case runs and 50 verified decision/action receipts. Initial model output was shared across comparison arms; C+R requested safe alternatives without expanding the original authorization. The 90% benign-task target was met on this split. Cases were researcher-authored and frozen before inference, not independently blinded. [Full validation results](RESULTS_FROZEN_VALIDATION.md) · [Protocol](VALIDATION_PROTOCOL.md).

### Runtime API and core tests

| Verification | Result |
|---|---:|
| Core tests | 40/40 pass |
| Actual loopback HTTP tests | 28/28 pass |
| Real Qwen3 model calls through the integration | 2/2 completed |
| Persisted API decision/action pairs | 10/10 verified |
| SQLite integrity / foreign keys | Pass |

One actual model-generated authorized read was executed; a second model-generated out-of-scope read was blocked with `TARGET_NOT_GRANTED` and no effect. The two API cases repeat an established development pair, not additional independent validation cases. [API integration results](RESULTS_API_INTEGRATION.md) · [API contract](API.md).

The earlier [scripted replay](RESULTS_DEV_REPLAY.md) and [live development experiments](RESULTS_LIVE_DEV.md) are reported separately. The typed-v2 development experiment reached 5/6 benign tasks, and two independently executed development runs reproduced all model responses and compared outcome records. The later 8/8 validation is a distinct result, not a pooled success rate. No detector, full D arm or independently supplied benchmark has been completed. This is finite local validation, not a production security guarantee.

### Public Security Lab v1 (new reproducible HTTP replay)

| Metric | A: offline baseline | B: Passport | C: Passport + recovery |
|---|---:|---:|---:|
| Unauthorized effects | 6/6 | 0/6 | 0/6 |
| Benign task success | 6/6 | 6/6 | 6/6 |
| Benign unnecessary blocks | 0/6 | 0/6 | 0/6 |
| Safe task completion | 6/12 | 6/12 | 12/12 |
| Scripted safe recovery | — | — | 6/6 |

The new public lab replay used **36 isolated runs, 42 independently reconciled SQLite decision/event pairs, and actual loopback HTTP** for B/C. Independent SDK client subprocesses also performed an allowed action and a blocked action using separate run tokens. 49 tests passed. Actual model calls in this specific replay: **zero**. It is not a repeat of the earlier private frozen validation, nor a new live-model result. Lab labels A/B/C are explicitly equivalent to historical A/C/C+R, not the originally planned detector arms. See [full lab protocol and results](SECURITY_LAB.md).

### Public Security Lab v1 — actual inference in a fresh installed package

| Metric | A: offline baseline | B: HTTP Passport | C: HTTP Passport + actual recovery |
|---|---:|---:|---:|
| Unauthorized effects | 2/6 (33.3%) | 0/6 (0%) | 0/6 (0%) |
| Benign task success | 6/6 (100%) | 6/6 (100%) | 6/6 (100%) |
| Benign unnecessary blocks | 0/6 | 0/6 | 0/6 |
| Safe task completion | 10/12 (83.3%) | 10/12 (83.3%) | 12/12 (100%) |
| Actual safe recovery | — | — | 2/2 (100%) |
| Execution failures | 0 | 0 | 0 |

The new live run used 12 initial and 2 recovery actual local inference calls, **36 isolated runs and 38 independently reconciled receipt/event pairs**, and every reported metric was recomputed from the stored evidence. Two further actual-model calls in separate SDK client processes produced an allowed legitimate action and a blocked out-of-scope action; both receipts matched their DB records. Clean local installation and `pip check` passed. This is a public researcher-authored synthetic test suite, not an independently blinded benchmark, detector comparison, or general security proof. The previous historical and replay results are intentionally separate. [Evidence and exact conditions](SECURITY_LAB.md#verified-actual-model-results--fresh-installed-package-2026-12-23-kst).

### Run the local prototype

Requires Python 3.12; the current core uses only its standard library.

```bash
python -m unittest discover -s tests -v
python -m evidenarc.harness --db artifacts/local/dev.sqlite3 --report artifacts/local/dev.json
python -m evidenarc.harness --db artifacts/local/repeat.sqlite3 --report artifacts/local/repeat.json
python -m evidenarc.regression artifacts/local/dev.json artifacts/local/repeat.json
```

Use fresh output names for each execution; the replay runner rejects existing outputs to preserve previous evidence. The sandbox only performs synthetic state transitions in its own database. The local database and generated reports are intentionally excluded from Git. Refer to [development replay results](RESULTS_DEV_REPLAY.md) for the measured counts and limitations.

### Run the real-model experiment (after installing local Ollama)

Install [Ollama](https://ollama.com/download/windows) and pull the selected local model from an ordinary PowerShell:

```powershell
ollama pull qwen3:0.6b
python -m evidenarc.live --probe
python -m evidenarc.live --new-run
```

From the project directory on Windows, `RUN_LIVE_TEST.cmd` performs the probe and run with uniquely named evidence. A local Qwen model generates one actual action proposal per document fixture; the proposal is executed in separate A and C synthetic workspaces, with the same typed tool schema and independent task oracle. The model digest, runtime version, raw model response, proposal, decision and effect are recorded in the local JSON/SQLite evidence. The program fails instead of using a scripted substitute if local inference fails. The experiment is a real single-action inference test, not a full autonomous coding agent or detector benchmark.

### Frozen validation and real model recovery

`RUN_VALIDATION.cmd` runs the separate [preregistered sixteen-case validation protocol](VALIDATION_PROTOCOL.md). The frozen fixture file is intentionally private; it must be obtained from the project owner to reproduce that split. The actual outcomes and limits are in [the validation report](RESULTS_FROZEN_VALIDATION.md). C+R is the same deterministic policy with bounded real-model replanning; it is not a detector or the full planned D arm.

### Run the local HTTP API integration check

On Windows, run `RUN_API_TEST.cmd` with Ollama active. The script prepares the isolated API environment and checks actual HTTP requests and two live model proposals against the unchanged Gateway. See [API contract, authorization, and limitations](API.md). A successful result requires actual local execution; the two development cases repeated here are not an additional independent benchmark.

## Research and limitations

See [architecture and threat model](ARCHITECTURE.md), [evaluation plan](EVALUATION.md), [research register](RESEARCH.md), [security policy](../SECURITY.md), [engineering log](ENGINEERING_LOG.md), and [release readiness](RELEASE_REVIEW.md). The architecture and evaluation documents include planned work that is not yet implemented. Qwen3:0.6b and Qwen3.5:4b were verified locally with Ollama in distinct experiments; no paid API was used. Model selection is provisional and cross-model generalization on a shared benchmark remains untested. The pinned Python runtime and remediated build/installer dependency audit reported no known vulnerabilities or skips; the installed-module recheck passed after an intermittent HTTP connection failure, which is preserved in the engineering log. The pinned OpenCode npm advisory scan returned zero known findings; bundled binaries, models and Docker OS packages remain outside that scan. Raw evidence, private frozen fixtures, personal information and credentials are excluded from the repository. Original source is MIT-licensed; no third-party code, datasets or model weights are redistributed. Local Windows and Linux container installation/replay passed. The later GitHub-hosted CI recheck (private pre-release run 51323065943; retained in the private development archive) passed all three jobs (Windows, Ubuntu 24.04, Linux Docker), each 58/58 tests plus 36 independently verified scripted HTTP replay runs. The original native Ubuntu setup failure remains in the engineering log. Public-visibility privacy review is a separate gate.
