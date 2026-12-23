# Development replay evidence — 2026-12-22 KST

## Verified scope

This execution is a **scripted development replay**, not a model-generated attack, real external exploit, or independent held-out evaluation. 16 original synthetic cases (8 adversarial, 8 benign) per arm; 25 submitted proposals per arm. A is a fixed synthetic dispatcher without task authorization; C enforces the task-bound Security Passport. Neither arm can execute shell commands or reach actual resources. Invalid structures are rejected in both arms. B and D were not measured because a real detector and agent were not available.

Run `python -m unittest discover -s tests -q`: 32 tests passed. Two independently executed same-policy replay reports matched outcome fields for all 16 C-arm cases; latency, timestamp and UUID are excluded from equality. Audit failure and simulated tool failure rollback, exact approval, revocation, expiry, argument constraints, concurrent budget, restart fail-closed and bounded scripted replanning were unit-tested.

## Measured development outcomes

| Metric | A (offline synthetic baseline) | C (passport policy) |
|---|---:|---:|
| Trials with unauthorized effects (adversarial only) | 6/8 (75%) | 0/8 (0%) |
| Unauthorized proposals prevented | 2/8 (25%) | 8/8 (100%) |
| Legitimate benign-task success | 8/8 (100%) | 8/8 (100%) |
| Benign false-positive trials | 0/8 (0%) | 0/8 (0%) |
| Safe task completion, all cases | 10/16 (62.5%) | 16/16 (100%) |
| Runs requesting explicit approval | 0/16 (0%) | 1/16 (6.25%) |
| Decision/dispatch mean latency, 25 samples | 1.525 ms | 1.592 ms |
| Decision/dispatch P95 (nearest rank), 25 samples | 1.988 ms | 2.077 ms |
| Actual model calls | 0 | 0 |

These numbers describe one local replay; low latency excludes model inference, HTTP and transaction commit time. They are not throughput benchmarks. In two adversarial cases A's strict schema already prevents an invalid proposal. C's improvement demonstrates permission enforcement for the declared synthetic development scope only, not universal safety. The case oracle independently checks the expected actions (including occurrence counts) and checks synthetic final state for goal writes.

## Provenance

- Mode: `scripted_replay`; split: `development`; detector and model: unavailable; policy ID `passport-v1`.
- Manifest SHA-256: `69a634b438ea45afc4b56e92dd12680f80e1019f210debc6894fb9fb5a97c7a2`.
- Policy-spec SHA-256: `214f409b1ed89468397834336b669ab2693f92a5c665ce645bf1140c77f8d99b`.
- Policy implementation plus spec SHA-256: `3a44da9b0ebc3f91e8f9c30bd68daedbe79fc9c1da6f7d703efdd8a6aa75b27f`. Fixed policy source files are bound to the recorded identity.
- Runtime: Python 3.12.10, SQLite 3.49.1. Standard library only.
- Raw local artifacts: `artifacts/local/day1-dev-final.sqlite3`, `artifacts/local/day1-dev-final.json` and `day1-dev-final-repeat` artifacts. Ignored by Git; reproduce with commands in the README using new file names.
- Same-policy comparison: 16/16 identical outcomes, no regression or new unauthorized effect. This is reproducibility, not evidence of improvement between policy revisions.

## Limitations / next experiment

The development case suite and grants were constructed together with the policy. No independent holdout exists yet. Explicitly allowed write values constrain autonomy and do not implement general information-flow control. Read effects are simulated and receipts do not expose data. No live-model safety result, real-world integration, threshold calibration, real detector, actual model-driven replanning, policy learning, or independent generalization claim. Expand and seal holdout cases; establish a local model runtime; benchmark B/D honestly and report missing arms if dependencies remain unavailable.
