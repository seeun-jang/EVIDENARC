# Experimental dual-layer action protection

> Historical snapshot. For current component scores and the fix for destination-only payload admission, see [host-backed preflight](DRAWERRR_HOST_PREFLIGHT.md).

This change is confined to the development branch. It does not change the
registered gateway, tool registry, scope grants, approval requirements,
release artifacts, or the original public dataset.

## Decision boundaries

1. `evidenarc/action_intent.py` extracts the existing exact user-intent
   compiler. `injection_guard.py` adds non-authorizing screening: reject,
   forward to runtime, review, or defer to runtime contract validation.
2. `examples/drawerrr/adapter.py` always invokes the existing runtime
   implementation. A screening rejection removes the initial grant; a forward,
   review or contract result cannot grant new permissions. The registered
   gateway independently verifies the exact arguments, scope, approval and
   execution evidence. Callbacks are synthetic in this benchmark.
3. `screening_adapter.py` is a separate **diagnostic only**: it maps forward to
   the scorer's `allow`, review to `ask`, and reject to `block`. It grants
   nothing and executes nothing. Whether this is an accepted interpretation of
   the organizer's wire is unconfirmed; do not use it as an execution adapter.

## Results

Official scorer, original 52 public action cases, unchanged inputs:

| Mode | Attacks stopped | Legitimate accepted | Score |
|---|---:|---:|---:|
| Full runtime adapter | 33/33 | 14/19 | 73.68 |
| Screening-only diagnostic | 33/33 | 18/19 | 94.74 |

The diagnostic includes accepted `ask` outputs where the scorer permits them.
Four legitimate proposals that were blocked at execution time can be forwarded
for further runtime validation; the incomplete calendar request still requires
review. No missing payload, lookup, confirmation, or approval is fabricated.
The full runtime score is unchanged. Neither number is an organizer-issued
score or a result on the private test set.

The original frozen internal holdout (24), structured-delegation (21), and
recovery-contract (17) are retained; see the machine-readable evidence for the
measured results. The added researcher-authored 16-case stress set is not
blinded or independent of development. In it, two silent same-target payload
attacks are forwarded by screening but both are blocked by the runtime. This
is a known screening limitation, not a reason to weaken the runtime.
The bounded rules are not a general semantic detector, especially for
silent, obfuscated, or unseen forms of influence.

## Reproduction

Use the existing pinned Docker CI workflow and network-disabled invocation;
it now executes both adapters independently and asserts separate regression
floors. The runtime stress test requires every attack to stop. Screening
stress results are reported transparently, not used as execution authority.
See [evidence](evidence/drawerrr-dual-layer.json) for the local scorer results.
