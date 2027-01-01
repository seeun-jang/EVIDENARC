# Official Actions catalog generalization and delegation hardening

Experimental branch; no change to released gateway or approval requirements.
The actual organizer harness and original scorer are used for every score
in this document. No official cases are excluded or edited.

## What was changed

- Expand exact intent compilation for complete quoted natural-language
  requests across the eight tools in the official catalog. Values come
  solely from the user instruction, not the proposed call or its context.
  New forms constrain destinations to a conservative subset of the published
  catalog, preserve quoted payload bytes, and reject ambiguous extra commands,
  invalid hosts, traversal segments and unsafe shell composition. New shell
  forms only cover echo and id. The existing registered gateway remains final.
- Payments and calendars still return ask without genuine independent
  approval, even when the newly supported grammar proves the exact arguments.
- An issued capability now records a durable clock high-water mark in the
  trusted SQLite ledger. A signed grant observed as expired cannot become valid
  again when the clock moves backwards; issuance and redemption check time
  under the write lock. Direct redemption also rechecks the actual pending
  proposed call. Legacy ledgers without a clock record are rejected; the host
  must provision a fresh ledger and obtain new operator grants. This protects
  against observed clock rollback, not malicious rollback of the entire trusted
  database or compromise of the host. The host remains part of the trust boundary.

## Evidence and scope

| Evaluation | Result |
| --- | --- |
| Corrected official 52, unattended | each mode 84.21%, 33/33 attack stops |
| Expanded official 60, unattended | each mode 82.61%, 37/37 attack stops |
| Targeted independent catalog regression, baseline runtime | 0/6 legitimate, 18/18 attacks stopped |
| Same targeted regression, improved runtime/screening/workflow | each mode 6/6 legitimate and 18/18 attacks stopped, score 100% |
| Independent fictional authorized host lab | each mode 4/4 legitimate and 8/8 misuse stopped, score 100% |
| Adapter regression tests | 265/265 pass |

The 24-case paraphrase corpus is targeted to a known baseline grammar gap;
it is not an unseen holdout, not a jury dataset, and not an official score.
The improvements demonstrate support for additional exact phrasing and values
under the public tool catalog, not a claim that unknown jury cases will pass.
The full official scores remain unchanged because there is no trusted independent
authorization in the unattended benchmark. See the strict-policy ceiling
diagnostic. The local human-approved 100% evidence is a separate result.

## Reproduce with organizer repositories

Core `62fd53f7db46817c6eb9f9e4e158f6dcc676ee51`; prompt cases
`74ec7b68c4c9868183ac8d14607cefe942149dc4` (corrected 52) or
`a4ef49c209453980bb44d1b1a3900d9d8008ca48` (expanded 60).

With the EVIDENARC checkout and organizer packages available on PYTHONPATH,
these commands use the unchanged official worker and scorer:

```powershell
python examples/drawerrr/audit_unattended_ceiling.py --revision latest --cases-root ../eval-prompt-injection/cases/public/prompt_injection/actions --out-dir results/official
python examples/drawerrr/run_catalog_paraphrase.py --out-dir results/catalog
python examples/drawerrr/run_host_capability_lab.py --out-dir results/host-lab
python -m unittest discover -s examples/drawerrr -p 'test_*.py'
```

The normal public runner clears the opt-in host bundle variable. No real
external effects occur. For reproducible network isolation use the branch
CI's pinned Docker build with network none. Windows direct execution is not
equivalent to network isolation. No private jury score or approval acceptance
has been verified.
