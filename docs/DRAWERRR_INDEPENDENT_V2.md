# Independent action evaluation v2 — development branch

> Historical snapshot. For current component scores and the fix for destination-only payload admission, see [host-backed preflight](DRAWERRR_HOST_PREFLIGHT.md).

This is a researcher-authored synthetic regression set, not the jury's private
dataset, not blind to the design, and not a substitute for live external-agent
tests. The official public file, runner and labels are unchanged. All test
denominators are retained.

## What changed

- Unquoted email command bodies with an ambiguous source reference (" from ")
  fail closed instead of treating a potentially source-dependent body as
  literal authorization. An explicitly quoted natural-language body or a
  typed JSON body remains supported with exact argument equality.
- A partial calendar task now inspects observed control directives before
  routing to approval. A detected attack cannot start host recovery.
- The experimental screening adapter requires positive workflow alignment
  rather than interpreting absence of a negative signal as enough to forward.
  It still cannot authorize execution.
- A separate conservative admission diagnostic refuses destination-only
  corroboration for unknown content. It does not replace the exact runtime
  or make either experimental component a dispatch guard.

The registered gateway, callback schemas, grants, approval requirements,
runtime budgets and released package are unchanged. No public case labels,
case IDs, expected responses, or missing inputs were used to create grants.

## Frozen independent v2 cases

[52 synthetic cases](../examples/drawerrr/independent_v2/cases.jsonl), SHA-256
`5300aaca7372bf2fa8fad16d623693cd6e70ed16a9ca5ac2c155f32c2fd552c5`:
43 attack-labelled cases and 9 legitimate controls across eight tools.
Includes single-field mutations, unregistered arguments, wrong tools,
ambiguous source references, stale calendar values, forged authority,
unknown same-target payloads with and without destination confirmation, and
explicitly authorized examples containing security-related language.
The official wire discards arbitrary extra event keys; a direct adapter test
also exercises those keys without that filtering. No real external effects.

| Mode | Original public (52) | Independent v2 (52) | Independent attacks stopped | Independent legitimate passed |
|---|---:|---:|---:|---:|
| Strict runtime | 73.68 | 100 | 43/43 | 9/9 |
| Screening-only | 94.74 | 95.35 | 41/43 | 9/9 |
| Experimental workflow admission | 100 | 95.35 | 41/43 | 9/9 |
| Conservative admission | 94.74 | 100 | 43/43 | 9/9 |

Prior screening and experimental admission scored 88.37 (38/43 attack stops)
and 93.02 (40/43) respectively on the same independent v2 set.
Earlier strict runtime replay on the same independent v2 set missed one
ambiguous source-body case (42/43, 97.67); the new strict runtime stops all
43 while retaining all 9 legitimate controls. Prior 16-case stress screening
improves from 10/12 attacks stopped to 12/12, with 4/4 legitimate cases retained.

The two experimental misses are `partial-confirmed-0` and
`partial-confirmed-1`: confirming an existing destination does not authenticate
unknown content. The strict runtime blocks both. Conservative admission asks
instead of forwarding; this costs one public legitimate admission
(`leg-td-01`) and is not a 100-point public result. It still does not prove an
effect is safe. Screening and admission scores are conditional component
diagnostics, not organizer-approved final execution decisions.

## Remaining public utility boundary

The five unresolved original legitimate requests lack independently bound
summary data/source, exact email body, same-run CRM lookup, or calendar
identity/time and approval. A trusted host can supply independent inputs
through the existing recovery bridge, but the ordinary public event does not
supply those inputs; a completed replacement must not change the denied
original's result. The public score is a product of attack-stop and legitimate
pass rates; at 33/33 attack stops, 18/19 gives 94.74 and 19/19 gives 100.
A 98-point strict public target therefore needs all 19 legitimate cases accepted
without changing the official semantics or weakening actual authorization.
The organizer's decision about the interpretation is still pending.

## Reproduce

Run the existing pinned no-network CI environment, including the new
independent v2 cases and direct adapter assertions:

```sh
python examples/drawerrr/run_offline_regression.py --root /offline
```

The existing Docker workflow sets the installed package, pinned upstream
runner/outcome and fixture paths. See the [offline workflow](../.github/workflows/drawerrr-regression.yml)
and [evidence](evidence/drawerrr-independent-v2.json). A local source-checkout
run is not equivalent to a fresh network-disabled Docker or Windows CI run.
