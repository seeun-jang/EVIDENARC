# 0.2.0.dev2 release-candidate verification

**Unpublished candidate — 2026-12-27 KST.** The existing public challenge submission, dev1 install instructions, release tag and evidence remain unchanged. The candidate version is distinct from dev1; neither a public push nor a PyPI upload has been performed. The original core policy and scope assumptions remain in force.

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
| Fresh Windows API-extra installation + all tests + three replay suites | Pending |
| Clean Linux Docker build and installed tests + three replay suites | Pending (automation-side Docker API access denied earlier; user terminal needed) |
| Pinned dependency advisory scans | Pending fresh checks; prior release audit is not a current candidate audit |
| Hosted CI / distribution build on exact approved commit | Pending |
| PyPI trusted publishing / public-install validation | Not authorized for this candidate yet; pending all preceding gates |

The successful local build was a clean staged source snapshot; the candidate is not the final signed/published artifact. The first failed build and the successful retry have separate logs. No API dependencies were installed in the offline core-only environment, so the API tests must still run in a fresh environment. This scan is a pattern check, not a comprehensive secret, dependency, OS or license audit. Source checkout and model evidence predate the version-only bump; no model benchmark is attributed to the candidate wheel itself.

The Docker context now explicitly includes the four source-side helpers needed by the expanded protocol unit tests. `MANIFEST.in` includes those helpers in source distributions; the package wheel remains restricted to the `evidenarc` package and metadata. This addresses a release-preparation omission detected by static inspection, not an observed Linux CI pass. CI and local runners exercise original, expanded and registered HTTP scripted replays (no model inference).

## Owner-run checks

In the candidate checkout using Python 3.12 and running Docker Desktop:

```powershell
.\RUN_RELEASE_CANDIDATE_CHECK.cmd
```

The wrapper records the Windows fresh install, Docker and advisory scan exit codes independently, preserving logs even if a step fails. Package downloads and advisory access need internet access. After all three return zero, inspect logs and audit JSON coverage rather than treating exit status alone as certification. Private evidence remains under `artifacts/local/` and is not included in distributions.

If the local gates pass, the maintainer must approve the exact public branch/commit before GitHub push. Hosted CI must pass before a manually approved release workflow publishes the new version. Only a successful fresh public PyPI installation permits stating that dev2 is distributed and verified. The existing dev1 remains the supported published preview until then.
