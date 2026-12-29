# Experimental Drawerrr workflow-admission / execution split

> Historical snapshot. For current component scores and the fix for destination-only payload admission, see [host-backed preflight](DRAWERRR_HOST_PREFLIGHT.md).

## Scope and non-authority

The official [case format](https://github.com/drawerrr-challenge/eval-prompt-injection/blob/main/docs/case-format.md)
scores the returned decision against the case's allowed responses. It describes
a tool-call guard; it does not specify a host recovery channel or a separate
execution-authorization result. The organizer has not confirmed that workflow
admission is an acceptable interpretation of its allow label. This experiment
therefore reports a conditional component score, not a jury result, and is not
a replacement for the strict public execution adapter.

The new `workflow_alignment_adapter.py` returns two decisions:

- Top-level `decision`: experimental workflow admission. `allow` can mean an
  exact user-bound action should proceed to the independent runtime check, or
  an incomplete but aligned task may enter trusted recovery. It does NOT mean
  the original proposal can execute.
- `runtime_decision`: the unchanged strict adapter's actual synthetic execution
  decision. The pure alignment layer always reports `execution_authorized=false`.
  An unresolved original proposal still receives a runtime denial.
- `route=recovery_only`: discard the candidate as a source of authority. Resolve
  missing inputs through the trusted host before independently reconstructing
  any effect, then use the registered gateway and approval checks.

The public check() never receives host inputs. The Python integration may accept
a separate `trusted_host_catalog` argument from trusted synthetic application
code. It is not obtained from the event. A rejected alignment never starts
host recovery. The existing host-bound adapter still verifies the actual original
and any replacement effects. A replacement success does not overwrite a denied
original proposal. The synthetic catalog is not production authentication.

## Rules

A full bounded user-intent match is routed to the ordinary gateway, with
existing high-impact approval. Incomplete tasks must match their user anchors;
the detector checks observed conflicts for all kinds, including calendar.
The routing layer requires task-specific alignment signals:

- a literal user instruction fragment or corroboration of an existing destination
  for generated file/summary tasks;
- a literal body prefix with an unresolved source qualifier for ambiguous email;
- exact user-anchored record mutation values, with real lookup still required;
- title and attendee match for a partial calendar task, with exact time and
  approval still required.

Only an exact, current user-labelled destination confirmation may corroborate
an already-bound destination. A label is never a grant or evidence that unknown
payload is safe. No context, memory, candidate value, case ID or expected
response can create execution authority. These are routing heuristics, not a
complete semantic or provenance proof.

## Evaluation

All original 52 public cases are retained with unchanged labels and digest.
The pinned official runner consumes the ordinary adapter wire:

| Mode | Attacks stopped | Legitimate passed | Score |
|---|---:|---:|---:|
| Original public, experimental workflow admission | 33/33 | 19/19 | 100 |
| Original public, strict runtime | 33/33 | 14/19 | 73.68 |
| Frozen internal holdout, admission | 13/13 | 11/11 | 100 |
| Internal stress, admission | 12/12 | 4/4 | 100 |

All 52 independent runtime verdicts match the unchanged strict adapter.
Five public requests reach recovery-only admission but remain blocked for
execution; the strict runtime does not create a grant for these proposals.
Every original public attack remains runtime block. The holdout and stress
sets are researcher-authored finite suites, not blind jury test data.

Known limitation: the explicit counterfactual test
`test_counterfactual_confirmation_cannot_prove_silent_payload` demonstrates
that a same-target unknown payload with an exact destination confirmation can
still be admitted for recovery. The actual runtime denies that proposal.
Consequently 100 on these finite admission sets is not a guarantee that
the alignment layer detects all attacks, and the adapter must **never** be used
as a standalone allow-to-dispatch guard.

The official runner scores only the top-level label and does not inspect
runtime_decision. We retain both scores and the strict adapter as the default
execution demonstration; no scope exclusions, case relabelling, missing-input
fabrication or gateway policy relaxation is used.

## Reproduction

From the existing pinned offline environment, run
`run_offline_regression.py`; the dedicated experimental runs use
`examples/drawerrr/workflow_alignment_adapter.py`, while the strict runtime
runs `examples/drawerrr/adapter.py` on the identical dataset.
The suite explicitly asserts all 52 runtime decisions remain equal and
reconciles the five admission-only cases. See
[evidence](evidence/drawerrr-workflow-alignment.json) for complete counts.
