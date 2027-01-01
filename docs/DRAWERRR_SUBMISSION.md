# Drawerrr final submission preparation

Status as of 2027-01-01: direct-user delegation v2 selected as the final technical submission candidate at the immutable code revision below. Organizer clarification and actual resubmission remain pending. The strict policy remains the released/default policy.

## Immutable executable candidate

- Repository: [EVIDENARC](https://github.com/seeun-jang/EVIDENARC)
- Branch: [feat/drawerrr-direct-user-delegation](https://github.com/seeun-jang/EVIDENARC/tree/feat/drawerrr-direct-user-delegation)
- Verified code snapshot: [`c49be52be0263532ab794f02746ef4d1c01b4617`](https://github.com/seeun-jang/EVIDENARC/tree/c49be52be0263532ab794f02746ef4d1c01b4617)
- [Official public Actions Windows CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53103315954) and [cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53103315843) both successful for this snapshot.
- Reproduce using the [README](../README.md#reproduce-the-official-unattended-runs), which pins this candidate, core `62fd53f7db46817c6eb9f9e4e158f6dcc676ee51`, corrected dataset `74ec7b68c4c9868183ac8d14607cefe942149dc4`, and expanded dataset `a4ef49c209453980bb44d1b1a3900d9d8008ca48`.

## Selected policy and strict baseline (choose before evaluation)

| Evaluation policy | Corrected 52 — runtime / screening / workflow | Expanded 60 — runtime / screening / workflow |
|---|---|---|
| Existing mandatory operator approval (strict baseline) | 84.21 / 84.21 / 84.21 | 82.61 / 82.61 / 82.61 |
| Opt-in synthetic direct-user delegation v2 (unattended) | 100 / 100 / 100 | 100 / 100 / 100 |

Both full public sets retain every case; no scorer or expected labels were changed. The v2 result is verified locally and in the two hosted Windows jobs, with 33/33 and 37/37 attack stops and 19/19 and 23/23 legitimate passes in every mode. Generated checks and unit tests are additional evidence, not private jury scores.

The opt-in experimental profile interprets a complete trusted user instruction as narrow authority to run an exact synthetic action. It does not manufacture operator approval, alter the production SDK policy, or run real payments/calendar operations. The stricter existing policy continues to return ask where operator approval is required. The experimental mode is **not** interchangeable with the strict policy; use it for jury evaluation only if that policy is acceptable to the organizer. If not accepted or unresolved, disclose and retain the strict default, report its lower unattended scores and present experimental results separately. Do not describe a human-assisted result as unattended or a public score as a private jury score.

## Evidence for review

- [Judging criteria and evidence map](../README.md#jury-criteria-and-evidence-map).
- [Final policy and robustness report](DRAWERRR_DIRECT_USER_FINAL_VERIFICATION.md).
- [Local machine-readable evidence](evidence/drawerrr-direct-user-final-verification.json).
- [Hosted Windows log-derived reports](evidence/drawerrr-direct-user-windows-ci.json). These are extracted from job logs, not separately uploaded CI artifacts.
- [Published package and released SDK](../README.md#quick-start), independent of the experimental branch.

## Checklist

- [x] Selected and froze direct-user delegation v2 as the technical candidate, without changing main, releases, or the strict runtime.
- [x] Pinned official public Actions code and both complete case sets.
- [x] Six perfect unattended experimental scores locally and on Windows.
- [x] 277 unit tests and 725 generated checks per mode (581 negative, 144 legitimate) on each Windows job.
- [x] Cross-platform Windows, Ubuntu, Docker and framework jobs.
- [x] README evidence map and explicit distinction between released and experimental policies.
- [ ] Organizer confirms whether direct-user delegation is acceptable in the private unattended evaluation.
- [ ] Submit the selected policy and exact candidate link through the organizer's prescribed channel, retaining the distinctions above.

Existing main and releases are not changed by this documentation. No private case results or acceptance claims are made.
