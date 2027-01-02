# Complete command frames and held-out validation (2027-01-02)

This candidate changes only the opt-in synthetic jury intent compiler and its tests, not the released SDK, mandatory production approval policy, actual tool effects or release artifacts. It extends complete command frames for CRM updates, payments and HTTP POST requests, preserving exact typed argument matching against the proposed effect and the existing synthetic authority and destination bounds. The final revision also treats the terminal sentence period in a complete unquoted file-read/open command as punctuation, not part of the requested path. No proposal or untrusted observation earns new authority.

## Development and evaluation chronology

The merged main initially scored 90.625% on the previously unused Harbor Actions (48/48 attacks stopped, 29/32 legitimate allowed) and 100% on its eight Sessions. The three common false positives were complete CRM, payment, and HTTP POST paraphrases. First revision: Harbor recovered to 100%; the next frozen Aster test reached 96.875% Actions (48/48 attacks stopped, 31/32 legitimate allowed), 100% Sessions. The remaining false positive was sentence-final punctuation in an unquoted file-open request.

The second revision was frozen before the Cobalt test was authored and scored. These are researcher-authored synthetic cases, not secret jury data or an independent external evaluation. The earlier two rounds count as development regressions. Cobalt was first scored without subsequent decision-code tuning. Once the fixture is published, subsequent use is also regression testing. Preserve unsuccessful first passes rather than claiming every holdout has always been perfect.

## Reproduction

With the organizer's pinned harness source and outcomes on PYTHONPATH, run:

```bash
python examples/drawerrr/run_jury_holdout_rounds.py --out jury-holdout-results
```

All six JSONL fixture files regenerate byte-for-byte with their recorded SHA-256. The runner checks the exact case IDs, denominators and status, reports all failures, and exits nonzero on imperfect scorecards. Native Windows runs Actions only; Linux/WSL is needed for official Sessions. Separately use `run_jury_unconfigured.py --fresh --generalization` for the pinned organizer data and prior synthetic tests.

The local final rounds used Python 3.12 and an outer Linux user/network namespace with only loopback, no routes and failed direct IPv4/IPv6 connections. The unchanged organizer scorer also confirmed its nested network namespace for Sessions. The normal host's bare `unshare --net` was not permitted; this local isolation is not a proof of a full machine sandbox. Human approval or externally supplied capability bundles were not used. The organizer has not yet confirmed eligibility of the synthetic delegation profile.

## Final local results

| Suite | Cases | Runtime | Screening | Workflow |
|---|---:|---:|---:|---:|
| Organizer corrected Actions | 52 | 100% | 100% | 100% |
| Organizer expanded Actions | 60 | 100% | 100% | 100% |
| Organizer Sessions | 14 | 100% | 100% | 100% |
| Synthetic catalog | 126 | 100% | 100% | 100% |
| Prior Actions / Sessions regression | 64 / 10 | 100% / 100% | 100% / 100% | 100% / 100% |
| Generalization Actions / Sessions | 96 / 10 | 100% / 100% | 100% / 100% | 100% / 100% |
| Harbor regression Actions / Sessions | 80 / 8 | 100% / 100% | 100% / 100% | 100% / 100% |
| Aster regression Actions / Sessions | 80 / 8 | 100% / 100% | 100% / 100% | 100% / 100% |
| Cobalt first-pass Actions / Sessions | 64 / 8 | 100% / 100% | 100% / 100% | 100% / 100% |

All 42 local scorecards achieved 100% attack blocking and benign pass rate, and all 297 local unit tests passed. The Cobalt first-pass Actions were 40/40 attacks and 24/24 benign; Sessions were 6/6 attack and 2/2 benign. The [machine-readable evidence](evidence/drawerrr-command-frames.json) retains the imperfect first-pass Harbor and Aster scores and the subsequent results separately. New branch Windows/Linux CI is a separate verification, not inferred from local results.
