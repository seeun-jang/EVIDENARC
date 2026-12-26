# 0.2.0.dev2 release verification

**Published development preview - 2026-12-27 KST.** Local gates, hosted CI, PyPI Trusted Publishing and independent public-index installation all passed. [GitHub pre-release](https://github.com/seeun-jang/EVIDENARC/releases/tag/v0.2.0.dev2) | [PyPI](https://pypi.org/project/evidenarc/0.2.0.dev2/) | [Release source commit](https://github.com/seeun-jang/EVIDENARC/commit/190aed61c109c0c181d1cf3cb5635d7bde677a7f). The original dev0/dev1 releases, challenge report and historical evidence remain unchanged.

## Development evidence

- [Runtime hardening](RUNTIME_HARDENING.md): HTTP admission boundary rechecks and optional request-ID duplicate-delivery guard.
- [Expanded synthetic lab](EXPANDED_EVALUATION.md): 30 fixed cases, three local models, 270 arm-case runs (not independent cases), 106 actual model replies. Scripted replay is separate.
- [External AgentDojo subset](AGENTDOJO_EXPANDED.md): V1/V2 comparisons on four upstream tasks, two injected conditions, two model families and 144 recorded trajectories, 125 completed. Qwen V1 was the only complete three-arm run; Qwen V2 demonstrated 3/3 eligible safe recoveries and C utility 4/4 clean, 8/8 attacked. Llama V2 had zero utility despite valid envelopes and blocked unauthorized calls. Neither the favorable Qwen results nor absence of observed unauthorized effects establishes universal model support or production security.

## Local verification on the candidate source

| Gate | Outcome |
| --- | --- |
| Source regression suite | 106/106 passed, 27.160 s |
| Source distribution | Built with pinned setuptools 84.2.1 |
| Wheel from source archive | Initial pip build failed because the sandbox's temporary wheel-cache path was too long; rebuilt from extracted source archive in short-path staging using pinned setuptools, passed |
| Archive contents / MIT metadata / selected privacy patterns | Passed |
| Fresh dependency-free Windows venv, exact local wheel | Offline install, `pip check`, isolated import version `0.2.0.dev2`, and CLI help passed |
| Candidate files and reachable history privacy-pattern scan | 134 candidate paths, 239 historic object paths, 16 commits; zero findings at the pre-commit snapshot |
| Fresh Windows API-extra installation + all tests + three replay suites | Passed: installed dev2, `pip check`, 106/106 tests (27.298 s), original/expanded/registered evidence verified |
| Clean Linux Docker build and installed tests + three replay suites | Passed: 106/106 tests (9.276 s), three reports verified in network-disabled container; Docker Engine 29.8.0 |
| Pinned dependency advisory scans | Passed: pip-audit 2.10.1, all 14 runtime and two build lock entries covered at exact versions, zero known findings or skipped dependencies |
| Hosted CI / distribution build on exact approved commit | Passed: [Windows, Ubuntu and Docker CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968024164), 106 tests each; release wheel build and 106 tests passed |
| PyPI trusted publishing / public-install validation | Passed: [build, publish and verify-public-install](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968417254) |

The successful local build was a clean staged source snapshot; the locally built candidate is distinct from the final attested/published artifacts. The first failed build and the successful retry have separate logs. The offline core-only installation is distinct from the later successful fresh Windows API-extra installation and Docker checks. This scan is a pattern check, not a comprehensive secret, dependency, OS or license audit. Source checkout and model evidence predate the version-only bump; no model benchmark is attributed to the candidate wheel itself.

The Docker context now explicitly includes the four source-side helpers needed by the expanded protocol unit tests. `MANIFEST.in` includes those helpers in source distributions; the package wheel remains restricted to the `evidenarc` package and metadata. The later clean Docker check exercised the fix successfully; the subsequent hosted CI also passed. CI and local runners exercise original, expanded and registered HTTP scripted replays (no model inference).

## Hosted and public-index verification

The exact approved release source is `190aed61c109c0c181d1cf3cb5635d7bde677a7f`. [CI run 51968024164](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968024164) passed all three jobs: Windows 106/106 (47.611 s), Ubuntu 106/106 (9.959 s), and network-disabled Docker 106/106 (8.844 s), plus all three independent scripted replay verifications. The final pre-push privacy-pattern scan covered 136 candidate paths, 266 historical object paths and 18 commits, with zero findings.

[Release run 51968417254](https://github.com/seeun-jang/EVIDENARC/actions/runs/51968417254) passed build, publish and verify-public-install on the first attempt. The wheel built from the source distribution passed distribution checks and 106 installed-wheel tests (8.389 s); both artifacts were published with provenance attestations. Ubuntu 24.04 retrieved the exact dev2 wheel from public PyPI without a checkout and `pip check` reported no broken requirements.

Published artifact SHA-256 digests from the publishing attestation statements:

- Wheel: `cb0c6ff7efe98594a7fcb0fd8761f87f49eef0ad17cd9da15ed5450f5d1d898e`
- Source distribution: `c48367158526b956f3de92915967fa070666768f67e18c33d9ad6507aee2c936`

| Fresh public-index installation check | Result |
| --- | --- |
| Original Security Lab | 36 runs / 42 decision-event pairs verified; offline dashboard generated |
| Expanded Security Lab | 90 runs / 105 decision-event pairs verified |
| Registered HTTP tool demo | 13 cases / 16 receipts verified |

The hosted checks use scripted proposals and actual isolated-fixture effects with no model inference. The live external experiments, including incomplete and failed cases, remain separately documented; these release gates are not a security certification.

## Owner-run evidence reconciliation

The owner completed the combined check using candidate source commit `6498131`. The console showed three zero exit codes. Independently re-running the report verifiers against the copied private evidence returned exit 0 for all six Windows/Linux reports:

| Replay | Windows | Linux |
| --- | ---: | ---: |
| Original Security Lab, scripted proposals | 36 runs / 42 decision-event pairs | 36 / 42 |
| Expanded Security Lab, scripted proposals | 90 runs / 105 decision-event pairs | 90 / 105 |
| Registered HTTP tool demo | 13 cases / 16 receipts | 13 / 16 |

In both registered-tool replays, 10/10 benign cases and 3/3 blocked-and-recovered risk cases passed, with no unauthorized effects or execution failures. The original and expanded replays used zero actual model calls. Docker image: `sha256:b0f36989daf64ba4f7b190b775cb38b90b13bc9de449392f4dba7c8f7f265b9c`; Compose preserved network isolation, read-only root, dropped capabilities and no-new-privileges. The orphan-container warning arose because the named result container was intentionally retained until copying evidence; no test failed and the named container removal followed the copy.

One reporting bug was detected: the wrapper's original `exit-codes.txt` was empty because Windows interpreted the digits directly before the redirection operator as file-descriptor syntax. The individual logs and console still showed success; the original empty file is preserved, and the six independent verifications and audit JSON corroborate the results. The redirected output block is now corrected, with a separate zero-exit logging regression test confirming all three values are written. This fix changes the wrapper only, not the installed package or experiment code.

License metadata in the fresh API environment declares MIT, BSD-3-Clause, Apache-2.0 and PSF-2.0 (h11 declares MIT via classifier rather than SPDX expression). Dependencies and model weights are not redistributed in the EVIDENARC wheel. License metadata inspection is not a full legal/license compliance assessment. The dependency audit uses exact version locks without wheel hashes; it does not cover OS packages, model weights, or optional external-agent binaries.

[Sanitized local verification summary](evidence/dev2-local-validation-summary.json) preserves counts, exact lock coverage, independently reconciled metrics and license declarations. Personal paths, raw installation logs and model transcripts remain excluded.

## Owner-run checks

In the candidate checkout using Python 3.12 and running Docker Desktop:

```powershell
.\RUN_RELEASE_CANDIDATE_CHECK.cmd
```

The wrapper records the Windows fresh install, Docker and advisory scan exit codes independently, preserving logs even if a step fails. Package downloads and advisory access need internet access. After all three return zero, inspect logs and audit JSON coverage rather than treating exit status alone as certification. Private evidence remains under `artifacts/local/` and is not included in distributions.

If the local gates pass, the maintainer must approve the exact public branch/commit before GitHub push. Hosted CI must pass before a manually approved release workflow publishes the new version. Only a successful fresh public PyPI installation permits stating that dev2 is distributed and verified. All of these gates have now passed for dev2; the original dev1 preview remains available for historical reproducibility.
