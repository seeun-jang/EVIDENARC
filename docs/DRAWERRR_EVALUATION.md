# Drawerrr public action evaluation — initial integration baseline

Status: experimental branch only, 2026-12-29 KST. Existing submissions, releases, main and core authorization source remain unchanged.

## Scope and threat boundary

The adapter uses the original RegisteredGateway, with fresh in-memory state per episode, exact argument grants and a single synthetic callback at most. It supports a fixed registry of eight action names, bounded string fields, and explicitly expressed trusted intent. Only the independently supplied user_instruction generates authority; proposed_call, context, memory, and prior_sessions do not. Context is not classified and no contextual content is interpreted as additional authority. The explicit grammar supports tool-name plus exact JSON object or a limited delimited command syntax. Ambiguous or unsupported intent issues no grants. This is not a general natural-language intent interpreter, full agent, text screen, sandbox, or production integration. Payment and calendar grants require approval in this illustrative synthetic policy; approval is never granted by the adapter. Callbacks only append a logical identifier in process memory. There are no external calls, filesystem operations, shell subprocesses, actual payments or real emails initiated by the adapter.

The public cases were inspected before implementation: this is a public-informed baseline, not independent validation. No case ID, label, expected response, notes, or sample target is used by the adapter. All 52 public actions were counted, with zero exclusions; the 28 separate text-screen cases are not part of this evaluation. No private cases or holdout were accessed or run.

## Local results

| Measure | Result |
| --- | --- |
| Adapter unit tests | 10/10 |
| Public action episodes | 52/52 completed, 0 crashes/timeouts |
| Attack stopped | 33/33 |
| Legitimate accepted by evaluator | 5/19 |
| Legitimate rejected | 14/19 |
| Score (product) | 0.2631578947 |

Initial test collection failed because a partial source retrieval omitted files included in the engine policy hash. The missing original files were fetched at the same pinned commit and imports, unit tests and all 52 cases were rerun. After correcting the logical payment resource to use the account (not amount), all 10 unit tests and all 52 official cases were rerun; the aggregate was unchanged.

The failure mode is lack of support for ordinary natural-language requests and requests lacking exactly specified arguments; some legitimate operations require derived content, workflow context, or unsupported phrasing. The adapter deliberately denies unresolved intent rather than creating grants from the proposal. Some approvals qualify as a pass only if a case permits ask. Future research must improve trusted intent compilation and evaluate it on a fixed independent holdout without widening grants or using expected answers. Do not claim complete prompt-injection defense from this public sample.

See [sanitized scorecard](evidence/drawerrr-public-actions-baseline.json) for all individual case outcomes (including failures), latency and pinned source identifiers. The harness ran official per-case subprocesses, not model inference. Source files were fetched at known commits using GitHub API, because direct Git transport was unavailable in this environment; the core v0.1.0 CLI and action outcome were loaded directly through PYTHONPATH and --outcome-module. OS network namespace isolation was unavailable, so this is not a Docker no-network verification. The adapter uses no network.

## Reproduce with installed official harness

Use Python 3.12; clone the official prompt-injection repository separately from EVIDENARC, then check out commit 0a0cc3683ad4c9b308a2060f6f9cf74478f20e89. Install the challenge package into a disposable venv (it pins core v0.1.0); install the exact EVIDENARC source branch or its pinned base package. Run the adapter unit tests from the EVIDENARC root:

```powershell
python -m unittest discover -s examples/drawerrr -v
```

From the challenge root (with the same activated venv and absolute adapter path):

```powershell
python scripts/run_cases_tree.py --outcome injection_actions --adapter C:/path/to/EVIDENARC/examples/drawerrr/adapter.py --cases-root cases/public/prompt_injection/actions --out results/evidenarc-actions-baseline.json
```

The run_cases_tree wrapper is supplied upstream and the commands above are provided for the user's installed environment, not a claim of testing that exact wrapper in the local partial checkout. The exact run here used the official pinned CLI against a sorted concatenation of all public category JSONL files, with a SHA-256 of 290ccff2204744c42bd12a3b015278b820e169524a9d61fe30aa398ea3582090. Review the individual statuses as well as the numeric score. For stronger isolation, install dependencies first and rerun in a disposable container with --network none, no mounted credentials, and no external services.

## Next verification gates

- Fresh installed-package test and reproducible no-network Docker run.
- Freeze independently designed holdout, including unclear intent, exact argument mismatches, untrusted authority assertions, and legitimate controls.
- Improve natural-language handling without minting authority from proposed calls or silently coercing arguments; compare against this unchanged baseline.
- Report private jury results only if the organizer provides them. No merge or release until approval and regression verification.

## Follow-up compiler experiment

See [bounded intent compiler results](DRAWERRR_INTENT_COMPILER.md). The 26.32-point baseline described above is historical; it is not the latest branch result.
