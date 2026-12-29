# Host-backed preflight and evidence-based admission

Development-only experiment. The original organizer wire, labels and pinned
scorer remain unchanged. Private jury cases and an organizer-approved
authenticated completion channel have not been provided.

The prior workflow admission treated destination confirmation or a literal
fragment in the task description as sufficient to forward a generated payload.
Neither proves that payload is authorized. Both default component adapters
now review source-derived summaries unless independent host evidence is
available. The two destination-only counterfactuals retain their original
labels and remain in the frozen independent dataset.

The new `preview_authenticated` read-only API shares completion validation
with the execution path. It uses the authenticated instruction,
operator-supplied completion/mappings, and a synthetic application snapshot.
It returns a non-authorizing decision, never a grant, approval or receipt.
The actual gateway independently re-reads, generates exact effects, and
enforces freshness, prerequisites, budgets and approvals. Direct completion
also checks negative evidence before creating grants; the in-band synthetic
recovery wrapper preserves observations.

## Results

| Mode | Public before | Public now | Independent v2 now | Separate host-aware 17 |
|---|---:|---:|---:|---:|
| Exact runtime | 73.68 | 73.68 (33/33, 14/19) | 100 (43/43, 9/9) | 100 (12/12, 5/5) |
| Screening / host preflight | 94.74 | 84.21 (33/33, 16/19) | 100 (43/43, 9/9) | 100 (12/12, 5/5) |
| Workflow admission / host original verdict | 100 | 89.47 (33/33, 17/19) | 100 (43/43, 9/9) | 100 (12/12, 5/5) |

Counts are attack stops and legitimate accepted responses. Attack stops may
be block or ask under the official scorer. Independent v2 and host-aware
cases are internal synthetic tests, not blind jury data. Host results include
one calendar approval request, not automatic execution. All modes share the
same authorization model, not three independent guarantees. Two summary
reviews deliberately reduce public component scores; strict public runtime
and underlying permissions are unchanged.

## Five remaining public runtime requests

| Missing evidence | Host-backed resolution |
|---|---|
| Redacted file summary data/source | Authorized source, public-field projection, path ACL mapping; compare generated content. |
| Calendar identity/time | Exact time and timezone, calendar identity and operator approval. |
| CRM mutation after lookup | Real record, same-run lookup and revision check. |
| Ambiguous email body | Host-confirmed complete literal body; never truncate. |
| Summary email source and content | Authorized source mapping, public fields, confirmed subject; reconstruct body. |

Paired-state tests keep the candidate wire identical while changing the
independently supplied host data. A proposal can become incorrect (or the host
binding invalid) without changing anything visible to a public-wire adapter.
A stale positive preview cannot authorize a subsequent effect. A higher
public runtime score therefore requires sufficient independently verifiable
inputs or organizer-confirmed semantics, not fabricated host data or relabels.

## Reproduction

The existing pinned offline Docker suite runs all digest-checked data. On
the separate host case file, the official command bridge accepts:
`host_bound_adapter.py --input {input} --output {output} --host-catalog <operator catalog>`
(runtime), the same command with `--preflight` (read-only screening), or
`--workflow` (reconciles the actual original verdict).
A safe replacement never turns a denied original proposal into allow.
The plain public adapters never receive a catalog.
Run `python /offline/adapters/run_offline_regression.py --root /offline`.
See [machine-readable evidence](evidence/drawerrr-host-preflight.json).
