# Direct-user delegation v2 final local and hosted verification

The experimental branch only, not the released SDK or the operator-approval
policy. The private jury dataset is unavailable. This is not a jury score or
evidence that the organizer accepts a distinct direct-user authorization policy.

## Findings and changes

The initial 571 generated cases (443 negative checks, 128 benign requests)
found two malformed calendar addresses that had been accepted and 32 explicit
payment/calendar paraphrases that were denied in each mode. The new opt-in
policy validates mailbox/DNS-label syntax without network lookups. For exactly
specified direct commands the bounded grammar supports conventional polite
prefixes and explicit alternative verbs. A fallback is available only on
legacy unknown intent; it requires independently parsed arguments to exactly
match the proposal and the existing strict gateway to return ask on the
canonical literal. Other explicit denials and incomplete tasks are unchanged.
Canonicalization never takes an argument from a proposal, memory, or observation.
The original instruction digest is retained in the result. The callback remains
a single synthetic in-memory marker; no operator approval is fabricated.

## Measured results

| Dataset | Runtime | Screening | Workflow | Attack/negative checks stopped per mode |
|---|---:|---:|---:|---:|
| Official corrected 52 | 100% | 100% | 100% | 33/33 |
| Official expanded 60 | 100% | 100% | 100% | 37/37 |
| Generated 725 checks | 100% | 100% | 100% | 581/581 |

All 144 legitimate generated requests passed per mode. The 725 combines the
571 development checks used to identify faults and 154 additional fresh-value,
alternate-form and mutation checks (16 legitimate, 138 negative). It is
researcher-generated, not external or private jury evidence. Negative checks
include malformed arguments and unauthorized calls, not 581 distinct attack
techniques. The earlier 571 checks stopped 441/443 and passed 96/128 legitimate
requests before the correction. All 277 local unit tests passed. A direct
regression against five listed older fixtures (holdout, independent_v2,
screening_stress, delegation_cases, recovery_cases) stopped 93/93 attacks
per mode; five legitimate strict ask verdicts became experimental allow
(legacy scope differs from the earlier 102-case evidence). An experimental
allow is not evidence of released-policy approval. No real effects occurred.

The original official core and dataset pins are unchanged. No case exclusions,
label changes, expected-answer lookup or external approval bundles. Local OS
network isolation was not independently verified. Organizer approval of this experimental policy is pending. Both hosted Windows jobs passed on the exact candidate commit `c49be52be0263532ab794f02746ef4d1c01b4617` on 2027-01-01. Each emitted three perfect official score lines, a complete JSON summary with zero failed IDs, 277 passing unit tests, and 725 generated checks per mode with zero errors. [Windows CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53103315954) · [log-derived JSON](evidence/drawerrr-direct-user-windows-ci.json). [Cross-platform CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53103315843) also passed all four jobs.

## Reproduction

Use the official pinned repositories and source paths in the README. For the
final v2 revision use the immutable tested commit `c49be52be0263532ab794f02746ef4d1c01b4617` (also pinned in the README). Run the same two official commands
with the matching dataset revisions. Additionally from the EVIDENARC checkout:

```powershell
$env:PYTHONPATH = (Get-Location).Path
py -3.12 -m unittest discover -s examples/drawerrr -p 'test_*.py'
py -3.12 examples/drawerrr/check_private_readiness.py results/private-readiness.json
```

The generated-check runner fails nonzero on any missed check or evaluator error.
[Machine-readable results](evidence/drawerrr-direct-user-final-verification.json).
