# Runtime hardening - published in dev2

**Status:** post-submission improvement included in the [dev2 preview](https://pypi.org/project/evidenarc/0.2.0.dev2/), starting from submitted commit `19dda7f`. This is not a claim about the published `0.2.0.dev1` package, a new security certification, or a new live-model benchmark score. Historical results, releases and the original challenge report are preserved.

## 1. HTTP admission after asynchronous body reads

The registered-tool HTTP endpoint originally authenticated the session and then awaited the request body. While the body was being read, the host could unbind that session. In a deterministic regression test using an actual loopback HTTP request, the host unbound the session immediately after the body read; the expected HTTP 401 was not returned on the original implementation. The synthetic lab HTTP proposal endpoint likewise accepted a request when the HTTP token was expired immediately after the body read while its underlying test passport remained valid.

Both adapters now authenticate again after the body has been parsed, immediately before admission to the gateway. The synthetic replan endpoint also checks the token at this boundary. The registered adapter checks both expiry and unbinding. Early authentication, body limits, existing policy checks and independent passport revocation are retained.

```
HTTP request → early authentication → bounded JSON read → re-authenticate
                                                        │
                                     invalid ───────────┴── valid
                                      HTTP 401              │
                                      no receipt            ▼
                                                     policy admission
```

This defines the final authentication check as admission, **not** a cancellation primitive: an already admitted callback may finish. The real application must still enforce ownership, transaction boundaries and any required cancellation semantics. The deterministic tests inject the control-plane change at the body-read boundary rather than relying on nondeterministic sleeps.

## 2. Optional run-scoped duplicate-delivery guard for registered tools

An application adapter may attach a stable, freshly generated identifier to one logical invocation. Direct Python and loopback HTTP callers share the same per-run namespace. A repeated identifier is rejected even if the proposal changes or is submitted as a replan. Only the SHA-256 digest of the identifier is stored, linked to the decision receipt. The claim and receipt share one SQLite transaction before callback invocation; a failed claim transaction cannot dispatch the callback. A failed outcome finalization leaves the claim and pending intent, and the run halts rather than blindly retrying. The previous argument schema and authority checks are unchanged.

```python
from uuid import uuid4

# agent is the proposal-only handle from RegisteredGateway.start(...),
# or RegisteredHTTPAgent from HTTPSessions.bind(...).
request_id = uuid4().hex  # create once per logical invocation in the adapter
receipt = agent.submit(proposal, request_id=request_id)
```

HTTP callers can use `Idempotency-Key: <32 lowercase hex characters>` on registered proposal and replan routes; the SDK sets it when `request_id` is provided. Invalid or repeated headers are rejected with HTTP 400. A previously claimed identifier yields `REQUEST_ID_ALREADY_USED` in the Python gateway, or HTTP 409 with that detail on the wire (the HTTP SDK surfaces `HTTP_409`). A replay never returns the previous callback result. Operators must reconcile the existing journal and application state after an ambiguous outcome; generating a different identifier to retry an uncertain write is unsafe. An intentional new proposal after approval or blocked-action recovery uses a new identifier.

The identifier is optional for compatibility and is not authority. It does not stop a caller from submitting distinct identifiers (which remain subject to scope, approval, lifetime and budget checks), deduplicate across newly created runs, prevent direct access to unmediated callbacks, or guarantee exactly-once external effects. There is no automatic retry, distributed idempotency service, callback timeout, or transactional coupling to external services. This experiment tests one trusted gateway and its local SQLite journal.

## 3. Reproduce the new regression tests

From the improved source checkout with Python 3.12 and the pinned API dependencies already installed:

```sh
python -m unittest discover -s tests -p test_runtime_hardening.py -v
python -m unittest discover -s tests -v
```

The suite exercises actual loopback requests, controlled expiry/unbinding, malformed and repeated headers, direct/HTTP shared duplicate handling, separate run scope and budget, approval and replan semantics, 16 concurrent deliveries of one identifier, commit visibility from a separate SQLite connection, rollback/unknown outcomes and opening the earlier journal schema without restoring authority. Tests use disposable synthetic callbacks and local databases. The old controlled A/B/C and coding-agent experiments are not redefined or pooled with this regression suite.

### Local results (2026-12-26, Windows / Python 3.12.10)

| Check | Observed result |
| --- | --- |
| Submitted source regression suite (before edits) | 75/75 passed, 22.587 s |
| Registered HTTP boundary before fix | 1/1 expected regression failure (401 missing) |
| Synthetic HTTP boundary before fix | 1/1 expected regression failure (401 missing at proposal route) |
| First hardening test iteration | 12/12 passed, 3.234 s |
| Final source regression suite | 90/90 passed, 20.140 s (75 original + 15 new) |
| Concurrent duplicate-delivery case | 1 executed callback / 16 deliveries; 15 duplicate rejections |
| Security Lab CLI replay + independent verifier | 36 runs, 42 decision/event pairs, 12 trace case records; metrics recomputed |
| Registered HTTP CLI replay + independent verifier | 13 cases, 16 reconciled receipts, 10/10 benign success, 3/3 risk blocked/recovered, 0 unauthorized effects, 0 execution failures |
| Linux Docker preflight | Failed: local Docker Linux engine unavailable; container tests not run |

The CLI replays used scripted proposals with real disposable effects and **zero model inference**. These are local source-level results, not fresh-installed-package, hosted CI, independent external security audit or live-model results. Private logs include the two reproduced failures, intermediate and final test runs, Docker preflight failure, CLI output and new evidence directories under `artifacts/local/hardening-20261226/` (Git ignored). Neither historical reports nor previously published release artifacts were changed.

## 4. Remaining release gates

- Record and independently review the complete local test results; rerun a fresh installed package and Linux container, then hosted CI before considering a release.
- Introduce a distinct prerelease version and update distribution metadata before building or publishing a new package. Do not republish or relabel the existing dev1 distribution.
- Review changes and sanitize evidence before making this branch public. Preserve the submitted commit and old release tags. Obtain the maintainer's approval before pushing, releasing or resubmitting.
- Continue independent evaluation with more diverse fixed test scenarios, another model family, and an external benchmark subset with measurable unauthorized proposals. Report denominators, failed cases, uncertainty and isolation assumptions explicitly.

## 5. Additional concurrent boundary regression (2026-12-28)

The boundary test suite was extended against the existing registered gateway
without relaxing or changing its authorization rules. Four new disposable
callback tests passed; the focused runtime-hardening suite passed 19/19.

| Concurrent/control case | Verified observation |
|---|---|
| 16 distinct delivery IDs, one allowed action, five recorded proposals | 1 callback, 4 action-budget blocks, 11 proposal-budget rejections |
| 16 simultaneous recoveries against one denial receipt | 1 authorized child callback, 15 stale-parent rejections |
| Revocation serialized with an already-admitted callback | Already-admitted callback completes; new delivery after revocation is blocked |
| 8 distinct submissions with a callback whose effect becomes uncertain | 1 uncertain callback, 7 halted-run blocks; a separate authorized run still executes |

These are controlled SDK/SQLite boundary regression tests, not a substitute
for adversarial model inference, production concurrency/load testing or
cancellation of an already-admitted external side effect. Prior test records
remain unchanged.
