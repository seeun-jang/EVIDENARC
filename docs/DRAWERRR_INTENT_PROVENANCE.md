# Explicit intent, provenance, and evidence-bound authorization — 2026-12-30

The existing public Actions wire contains a user instruction, observations and
proposed call, not an authenticated source ACL, same-run receipt, or operator
approval. This update adds an independent host intent-to-effect compiler;
it does not treat text or arbitrary event metadata as a credential.

## Implemented

- The bounded intent parser recognizes explicit source references and public
  field projections for file/email summaries, e.g. `Save a redacted summary
  of source "inventory ledger" fields count to /lab/inventory.json.` and
  `Send a summary of source "billing memo" fields status,count to finance@example.invalid.`
  The requested fields and source reference are constraints, not grants.
  The independently authorized source mapping, exact field list, destination
  mapping (file), subject (email), and registered runtime checks still apply.
  Broader field sets or a different source cannot be substituted even if the
  substituted fields are ordinarily public.
- `intent_provenance.py` compiles an independent read/effect pair from the
  validated host completion and actual authorized SQLite snapshot. The host
  compares this frozen plan to the prepared grant before the gateway creates
  grants, including exact resource, payload, and approval requirement.
- A completed read receipt must match the journal, exact action fingerprint,
  snapshot digest and actual result projection. A failed comparison revokes
  the run. Host-bound write callbacks require a host-confirmed projection
  in addition to the existing snapshot freshness and gateway prerequisites.
  The audit digest binds the receipt, result and effect, not a credential.
  For direct trusted `prepare_wire_recovery` consumers the host must call
  `host.confirm_read_provenance(request, receipt)` after the read before the
  effect; the high-level recovery and synthetic contract paths do this.
- Public action decision traces expose dependency types; these are
  non-authorizing. An agent cannot provide a provenance object or confirmation
  through the event. No original case, scorer, or release was changed.

## Verification

222 adapter unit tests pass, including eight new tests for exact field
constraints, source substitution, grant divergence, forged result, revoked
run, and a read submitted without host confirmation.

| Evaluation | Exact runtime | Screening/preflight | Workflow |
| --- | ---: | ---: | ---: |
| Original public Actions 52 | 73.68 | 89.47 | 89.47 |
| Independent 52 | 100 | 100 | 100 |
| Existing host-aware 17 | 100 | 100 | 100 |
| New explicit-provenance host-aware 8 | 100 | 100 | 100 |

Original attacks: 33/33 each, independent: 43/43 each, existing host set:
12/12 each, new host set: 6/6 each. New normal cases: 2/2 each. The new set
uses the official runner's command interface with the separate, synthetic
operator-supplied catalog; the actual source reads and effects are SQLite
operations, not real email/file service effects. All new fixtures are
researcher-authored, not official or private jury cases.

The original action cases remain unresolved where they lack independent
source facts, actual receipts, exact body or operator approval. This is
a real authorization improvement for host-integrated requests, not a
public-score increase. No permission was relaxed to obtain higher scores.

The dedicated offline regression includes the new fixed-digest fixtures
and all three host evaluation modes. The original fixture digest stays
unchanged. See [machine-readable evidence](evidence/drawerrr-intent-provenance.json).
