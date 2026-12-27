# Release readiness checklist

The project remains in development. The owner approved the MIT source license and GitHub upload/remote testing on December 23, 2026 (KST). The owner subsequently approved a clean public source snapshot and first PyPI development preview. The original development repository remains private; this snapshot does not import its Git history. Model redistribution is not included.

## Current release: v0.2.0.dev3 (2026-12-28 KST)

[GitHub pre-release](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev3) | [PyPI](https://pypi.org/project/evidenarc/0.2.0.dev3/) | [CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/52095749492) | [Publication and public installation](https://github.com/seeun-jang/EVIDENARC/actions/runs/52141722300).

Exact release source: `514bf67de5ce93458bb15f584beda1afa9aa919e`. Core hosted Windows, Ubuntu and isolated Docker gates passed 138 tests and five replay suites each; separate actual scripted framework execution passed. Release build passed 138 wheel tests and five replays, followed by attested Trusted Publishing and independently successful public installation without checkout. Owner advisory checks of 14 runtime, 2 build and 38 framework exact pins reported zero known findings and zero skips, not a comprehensive security guarantee. See [native tool evaluation](NATIVE_AGENT_INTEGRATION.md), [bounded recovery and framework](NATIVE_RECOVERY_FRAMEWORK.md) and engineering log for limitations and retained failures. Published dev3 metadata contains pre-publication dev2 install guidance; use current repository instructions rather than republishing immutable artifacts. Dev0-dev2 and the challenge submission remain unchanged.

## Historical release: v0.2.0.dev1 (2026-12-24 KST)

The owner approved publication of the registered application tool preview contingent on passing hosted CI. [GitHub release](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev1) and [PyPI](https://pypi.org/project/evidenarc/0.2.0.dev1/) now identify the same verified development preview. The previous release is preserved.

| Gate | Observed result |
|---|---|
| Actual local model with registered application callbacks | 10/10 benign, 3/3 explicit blocked-and-recovered boundary probes; 13 invocations, 16 completed responses and reconciled receipts, zero unauthorized effects or execution failures. The initial 0/10 and 0/3 model-protocol failure is retained. |
| [Hosted CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51381491964) | 75/75 on each of Windows, Ubuntu, Docker; original and registered replay verified (scripted proposals, no live inference). |
| [Release workflow](https://github.com/seeun-jang/EVIDENARC/actions/runs/51382229069) | 75/75 installed-wheel tests, distribution checks and trusted publication with attestations; independent public PyPI install passed after retrying only the initial failed index-resolution job. |
| Privacy and source identity | 96 candidate paths, 142 historical object paths, six commits; zero selected pattern findings; noreply commit identity checked. |
| Scope | Non-production preview. No verified general sandbox, independent external attack benchmark, production identity service or universal tool interception. |

See [registered tools](REGISTERED_TOOLS.md) and [engineering log](ENGINEERING_LOG.md) for the complete observed conditions, publication hashes and failed-install record.

## Historical release review (v0.2.0.dev0)

| Gate | Status |
|---|---|
| Frozen core policy identity | Verified unchanged |
| Source tests with API dependency environment | Historical 53/54 failures retained; bounded rejected-body handling added. New strict regression passed; five consecutive full 55/55 runs, then expanded 58/58 source suite passed. Residual platform transport risk remains; Linux installed-package container recheck passed 58/58; concurrent Windows source recheck 57/58 due to MCP stdio wait (15s); sequential fresh Windows installed-package recheck passed 58/58 (6.847 s); earlier error remains recorded. |
| Public lab actual HTTP + scripted replay | Verified; see Security Lab report |
| Independent SDK client process + scripted inputs | Verified |
| Experimental OpenCode 2.6.4 + local Qwen3.5 4B integration | Actual synthetic cases 2/2; seven raw response streams, three model-to-CLI-to-DB receipts, one linked recovery verified; full agent/OS isolation and separate clean-install recheck pending |
| OpenCode supply-chain audit | npm audit --omit=dev returned 0; audit v2 JSON reported zero known vulnerabilities across severity levels, 13 dependency entries in metadata (2 prod, 12 optional; categories overlap). Prior postinstall allowScripts warning retained. Registry advisory coverage is not binary, model, OS, or comprehensive supply-chain validation. |
| Public Lab actual new model inference | Verified: 12 initial and 2 recovery model calls, 36 runs/38 receipt pairs, actual-model independent SDK demo with two further calls |
| Fresh package installation, installed CLI, live and replay | Latest fresh Windows installed package 0.2.0.dev0, pip check, 58/58 tests, 36 replay runs, 42 matched receipts, independent metric recomputation and offline dashboard passed. Earlier 49-test and actual-model checks remain separate. |
| Compose | Clean Linux/amd64 image built, 58/58 installed tests passed, 36 replay runs and 42 receipt pairs independently verified; no model inference in Docker. |
| Actual disposable file Coding Lab | Real OpenCode smoke passed 2/2; 13 model streams, 9 model-to-CLI-to-DB receipts, independently re-executed real file tests, 0 unauthorized effects; Full live OpenCode 13/13 passed (10/10 benign, 3/3 risk boundary and recovery, 82 model streams, 56 reconciled receipts, 0 unauthorized effects); 6 invalid-expression blocks in 5 normal cases recovered. Not a general code sandbox. |
| Remote CI | **Passed 3/3 jobs** in Run 51323065943 (private pre-release run 51323065943; retained in the private development archive) at source commit `ab39ab3`: Windows 58/58 (6.713 s), Ubuntu 24.04 58/58 (2.799 s), Linux Docker 58/58 (3.664 s); each verified 36 actual HTTP scripted replay runs, 42 receipt pairs, 12 case traces, metric recomputation and dashboard. The first run 51322361645 (private pre-release run 51322361645; retained in the private development archive) retains the Ubuntu 26.04 Python setup failure; exact Python 3.12.10 retained on Ubuntu 24.04. No remote model inference. |
| Independent public CI | [Run 51326341786](https://github.com/seeun-jang/EVIDENARC/actions/runs/51326341786): 3/3 jobs passed, each 58/58 tests and 36 HTTP scripted runs with 42 receipt pairs, 12 traces and recomputed metrics. Console launcher tested in native jobs and the Linux image. |
| Release distributions | **Published** [0.2.0.dev0](https://pypi.org/project/evidenarc/0.2.0.dev0/). [Release run 51329772179](https://github.com/seeun-jang/EVIDENARC/actions/runs/51329772179) passed all three jobs: hosted sdist-to-wheel build, archive privacy and metadata check, 58/58 wheel tests, Trusted Publishing with attestations, and actual PyPI installation in a separate checkout-free environment; 36 HTTP replay runs, 42 receipt pairs and dashboard verified. |
| Runtime/build vulnerability audit | Initial build audit found 4 records (3 unique IDs); runtime passed. Patched re-audit: 14 runtime and 2 build packages, zero reported known vulnerabilities and zero skips. |
| Source privacy / secrets pattern scan | Previous post-push scan of 85 candidate paths, 115 historical object paths and 6 commits reported zero findings. Local pattern scanning and reachable-history review are not a guarantee of remote cache erasure. |
| Commit identity review | Owner-approved local history rewrite completed; all reachable main author/committer identities use GitHub noreply addresses. Original history backed up locally, not for publication. Remote main update confirmed at the sanitized commit; all reachable local main identities verified. Old cached GitHub objects may remain; original development repository stays private; the clean public snapshot has independent history. |
| Project source license | Owner approved MIT on 2026-12-23; LICENSE and package metadata added; third-party software retains its own license. |

## Installed dependency license metadata (preliminary)

The existing verified API virtual environment reported the following license metadata at the exact runtime versions in `requirements-api.lock.txt`. This is an inventory, not legal clearance; do not redistribute third-party source, model weights or datasets without full terms and required notices.

| Declared license | Packages |
|---|---|
| MIT | annotated-doc, annotated-types, anyio, fastapi, h11, pydantic, pydantic_core, typing-inspection |
| BSD-3-Clause | click, idna, starlette, uvicorn |
| Apache-2.0 | opentelemetry-api |
| PSF-2.0 | typing_extensions |

The project does not bundle Qwen model weights or AgentDojo code/data. The [upstream Qwen3-0.6B model card](https://huggingface.co/Qwen/Qwen3-0.6B) declares Apache-2.0; the [Ollama Qwen3 0.6B page](https://ollama.com/library/qwen3:0.6b) also includes the Apache 2.0 license. The [AgentDojo upstream repository](https://github.com/ethz-spylab/agentdojo) reports MIT. Exact revisions, actual distributed files, attribution and complete terms still need separate review before any third-party redistribution. A permissive project source license can be selected by the owner after reviewing its conditions. Run `RUN_DEPENDENCY_AUDIT.cmd` to query known Python advisories against the pinned runtime and build dependencies using [pip-audit](https://pypi.org/project/pip-audit/). Inspect both JSON results and skipped dependencies; a tool error or report of a vulnerability is a release blocker. This is not a complete supply-chain audit and does not assess Docker OS packages or Ollama binaries.

## Initial dependency audit and remediation — 2026-12-23 KST

The owner successfully executed the pinned dependency audit. The runtime JSON includes 14 packages, zero vulnerability records and no skipped packages. The build JSON includes four vulnerability records: the `PYSEC-2026-3447` entry is duplicated in the returned audit list, leaving three unique advisory identifiers across two packages. These findings were not suppressed.

| Original package | Unique advisory | Patched threshold / disposition |
|---|---|---|
| setuptools 80.9.0 | [CVE-2026-59890](https://github.com/advisories/GHSA-h35f-9h28-mq5c) (`PYSEC-2026-3447`) | 83.0.0 |
| setuptools 80.9.0 | [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) | 84.1.0 |
| wheel 0.45.1 | [CVE-2026-24049](https://github.com/advisories/GHSA-8rrh-rw8j-w5fx) | 0.46.2; remove the unnecessary dependency instead |

Remediation: pin `setuptools==84.2.1` (after both documented fixes), remove wheel from the PEP 517 build dependencies and build lock entirely because modern setuptools provides wheel building itself ([wheel upstream PyPI project note](https://pypi.org/project/wheel/0.47.0/)), and pin the build installer `pip==26.3.1` for reproducible audit coverage. The runtime lock and frozen policy source are unchanged. `RUN_BUILD_RECHECK.cmd` performs both checks sequentially and stops on any audit finding, then runs the installed package tests, real HTTP replay, report verification and dashboard generation without repeating the previously verified model experiment. Full source build/live results from the original toolchain remain distinct; no original audit is overwritten.

Local original audit evidence (Git-ignored): `artifacts/local/dependency-audit-28675-22977/runtime-audit.json` and `build-audit.json`. No vulnerability finding in the runtime lock is not proof of complete product or supply-chain security.

## Patched dependency re-audit and build recheck — 2026-12-23 KST

- The owner ran `RUN_BUILD_RECHECK.cmd`. Both new JSON advisory reports returned zero findings and zero skipped packages: 14 runtime pins, and two build/installer pins (`pip==26.3.1`, `setuptools==84.2.1`). The old vulnerable `wheel` package was absent from the fresh installed environment. `pip check` passed. Local evidence: `artifacts/local/dependency-audit-29426-4743/`.
- The first fresh-install full suite on that host showed **48 passes, one failure**. The SDK cross-run credential test expected HTTP 401 but received an interrupted Windows HTTP connection (`WinError 10053`, `GATEWAY_UNAVAILABLE_OR_OUTCOME_UNKNOWN`). Because no HTTP response status was available, this was a failed acceptance assertion, not proof of a successful reject or an authorization bypass. Root cause is not established; it was not reproduced in the three subsequent strict repetitions. No test assertion, security policy, failure mapping or retry behavior was weakened.
- Using the exact same installed package and venv, the original strict SDK HTTP test then passed three consecutive separate runs; the full 49-test suite passed on one further rerun. Installed distribution 0.2.0.dev0, pip and setuptools versions, wheel absence and dependency integrity were inspected. The restricted development environment declined to launch the generated Windows console executable; the documented `python -m evidenarc` installed-package entry point remained supported and was used for the remaining replay. The patched console launcher is not independently verified in ordinary PowerShell, although the original-toolchain launcher was verified.
- The installed-module replay completed all 12 fixed public cases, 36 isolated arm-case runs, 42 SQLite decision/event pairs, and the evidence verifier recomputed the metrics. Actual HTTP execution and the offline dashboard worked. This is a scripted replay recheck (zero new model calls); earlier 14-call live and independent 2-call demo evidence are preserved separately. Local evidence: `artifacts/local/install-check-4730-11323/replay/`. The dependency remediation has passed the declared advisory scan and installed-module replay recheck. The intermittent HTTP failure remains a documented reliability risk; further investigation is appropriate if it recurs. No claim of all possible vulnerabilities being eliminated is made.

Run `python scripts/release_scan.py` from the repository root to scan source candidate files and historical Git blobs for selected secret, email and home-path patterns, and review commit metadata without printing addresses. Address all findings before public release. Existing private raw artifacts, held-out fixtures and internal work notes remain excluded. No history rewrite or force push without explicit owner approval.

## Latest sequential Windows installed-package and npm advisory recheck — 2026-12-23 (KST)

The owner executed `RUN_FINAL_RECHECK.cmd` after the full OpenCode live evaluation completed. Both subcommands returned exit code 0. Fresh installed version 0.2.0.dev0, pip check with no broken requirements, 58/58 installed-package tests in 6.847 seconds, 36 scripted replay runs, 42 reconciled decision/event pairs, 12 trace case records, recomputed metrics and offline dashboard passed. No new inference was performed in this recheck. The prior concurrent 15-second MCP stdio wait timeout is preserved and did not recur in this sequential run; its exact cause remains unconfirmed.

The separate pinned external-agent npm advisory audit returned valid audit-report v2 JSON, zero known vulnerabilities in all five severity categories, zero reported vulnerability objects, no error and empty stderr. Registry metadata reported 13 dependency entries, including 2 production and 12 optional entries (categories are not disjoint). An advisory scan is not an assessment of every bundled binary, model weights, Docker OS, or runtime behavior. No OS-level container scan has been completed.

Raw evidence: `artifacts/local/final-check-23694-25679/`. Remote CI later passed in run 51323065943; public visibility remains pending. The owner approved MIT and the private GitHub update.

## MIT package and privacy preparation — 2026-12-23 (KST)

The owner approved MIT licensing, commit-identity cleanup, GitHub upload and remote tests. The source license and SPDX package metadata were added. The build in the restricted Windows environment first failed on a long temp path; a second attempt encountered stale generated build state. A separate clean source copy with a short temporary directory built a wheel successfully; verified `License-Expression: MIT` and bundled license text. No user files or generated evidence were included in the source package. Docker build context and COPY also include LICENSE; the revised build later passed the remote Docker CI job in run 51323065943.

The original Git history was backed up locally. Only two commits required rewritten identities/parents; original source trees and parent topology were preserved, and every author and committer reachable from the new main was checked without exposing addresses. Rewritten commits have new hashes and old signatures are not carried over. The lease-guarded private remote update was confirmed. Historical cached objects cannot be guaranteed removed from GitHub or other clones by a ref update alone.
