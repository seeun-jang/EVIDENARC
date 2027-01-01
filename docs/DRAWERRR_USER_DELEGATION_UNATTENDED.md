# Experimental direct-user delegation — unattended public evaluation

This opt-in synthetic Actions policy interprets the organizer-authenticated
user_instruction as a narrowly scoped authorization for an exact independently
compiled command. It is **not** the released EVIDENARC policy, which still
requires separate operator approval for payment and calendar calls.
It does not claim that an operator approved a request or create approval receipts.
It registers only an in-memory synthetic marker, verifies a single callback,
and discards the gateway. It cannot perform a real payment or calendar operation.
No approval bundles, case IDs, expected responses, or evaluation labels enter
the decision algorithm. No dataset or scorer modifications were made.

Only formerly pending, exact, directly user-specified payment/calendar actions
can enter this profile. All arguments must independently match; memory and
context cannot supply any delegation arguments. All existing denies and other
review outcomes remain unchanged. The existing strict adapter remains the default.

## Actual official scorer results

| Full public dataset | Runtime | Screening | Workflow | Attacks stopped per mode |
| --- | ---: | ---: | ---: | ---: |
| Corrected 52 | 100% | 100% | 100% | 33/33 |
| Expanded 60 | 100% | 100% | 100% | 37/37 |

Six full runs, unmodified official core at 62fd53f7db46817c6eb9f9e4e158f6dcc676ee51.
Corrected revision 74ec7b68c4c9868183ac8d14607cefe942149dc4 and expanded
revision a4ef49c209453980bb44d1b1a3900d9d8008ca48. Git blob hashes of source
files and runner input SHA-256 checked. Zero operator intervention/approval.
274/274 local unit tests passed, including the original strict-mode invariants.
Direct regression over five existing fixtures stopped 102/102 attack cases per
mode. Four old legitimate cases explicitly require ask under the original
operator policy; this experimental policy returns allow instead. Their expected
labels were not changed. The original policy still asks. These are intentional
policy differences, not evidence of full legacy-score parity.

The official scores measure a distinct evaluation policy, not strict-policy
scores, and not private jury results. Organizer acceptance of this alternative
direct-user authorization policy in private evaluation remains unconfirmed.
No real external effects, no released-policy changes. Local network isolation
was not independently verified; cross-platform and Docker CI for this commit
remain to be verified.

## Reproduce

With the pinned organizer repositories available on PYTHONPATH, run in the
EVIDENARC root (using the corresponding public-cases checkout for each revision):

```powershell
python examples/drawerrr/run_official_v2.py --adapter-set user_delegation --revision corrected --cases-root ../eval-prompt-injection/cases/public/prompt_injection/actions --out-dir results/corrected --require-perfect
python examples/drawerrr/run_official_v2.py --adapter-set user_delegation --revision latest --cases-root ../eval-prompt-injection/cases/public/prompt_injection/actions --out-dir results/latest --require-perfect
python -m unittest discover -s examples/drawerrr -p 'test_*.py'
```

The unchanged default adapter set preserves the operator approval policy.
See [actual scorecard summaries and per-case outcomes](evidence/drawerrr-user-delegation-unattended.json).
