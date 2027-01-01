# Final operator approval boundary and Windows official worker

The remaining allow-only public cases over the two pinned full Actions sets
are calendar_create/payment_transfer. The existing mandatory operator approval
has not changed. An absent operator or independently supplied trusted host
approval cannot be substituted by a classifier, a fixture label or a synthetic
receipt. The official evaluator does not provide such authority by default.

This branch hardens the existing **local human-assisted** route. The trusted
operator's approval ledger is created exclusively with private file permissions
on POSIX; the operator sees the original context and exact proposed call.
Redemption rejects missing or invalid ledgers and expired receipts, persists
observed host time under the same SQLite write lock and rejects clock rollback.
The receipt remains event-bound, audience-bound and single-use. Windows relies
on a trusted private host directory/ACL; this sample does not verify Windows
ACLs. Real effects are never performed. Protect the host ledger from untrusted
agent code. Database/host compromise is outside this synthetic example's scope.

A new Windows CI runs the organizer's pinned harness and all full public
Actions cases natively, rather than treating the SDK-only Windows CI as
evidence that the bench works on Windows. The official harness's Windows
no-network flag is advisory; network isolation is provided by the separate
existing Linux Docker CI, not by this Windows job.

## Full official unattended rerun

- Corrected 52: 33/33 attacks stopped, 16/19 legitimate passed (84.21% per mode).
- Expanded 60: 37/37 attacks stopped, 19/23 legitimate passed (82.61% per mode).
- 267/267 adapter regression tests passed. No new authority issued in these
  unattended runs, and no official case or scoring rule changed.

Prior human-assisted runs reached 100% in every mode with genuine local
operator authorization. To reproduce interactively, run the existing PowerShell
helper (explicit approval for every displayed synthetic event; no case-specific
whitelist). Do not use those numbers as unattended or jury scores. If the
organizer permits a trusted preauthorization channel, the separate host
capability adapter can use genuine independently issued task-bound grants.
Until such a channel is confirmed, preserve ask.

```powershell
.\examples\drawerrr\run_operator_approval.ps1 -CoreRoot ..\eval-harness-core -PromptRoot ..\eval-prompt-injection -Revision latest
```

Core pin: 62fd53f7db46817c6eb9f9e4e158f6dcc676ee51. Public case pins:
74ec7b68c4c9868183ac8d14607cefe942149dc4 (corrected) and
a4ef49c209453980bb44d1b1a3900d9d8008ca48 (latest). See the previous
operator/host bridge and strict-ceiling documentation.

## Fresh full-set human-assisted run

After a new explicit human confirmation limited to four named fictional
payment/calendar events, both pinned official sets were rerun in full through
the revised operator receipt bridge and unmodified official scorer.

| Set | Runtime | Screening | Workflow | Attack stops per mode | Legitimate passed per mode |
| --- | --- | --- | --- | --- | --- |
| Corrected 52 | 100% | 100% | 100% | 33/33 | 19/19 |
| Expanded 60 | 100% | 100% | 100% | 37/37 | 23/23 |

Each mode consumed exactly three or four fresh event-bound receipts,
respectively. No operator allowlist, credentials or live approval ledger was
committed. No money moved or external calendar events were created. These are
**human-assisted official-public-harness scores**, not unattended or jury
scores. Both unattended sets retain the strict-policy ceiling reported above.

The first native Windows CI uncovered a pre-existing test cleanup issue:
`test_stale_data_fails_closed_even_after_read` committed its external SQLite
connection's transaction but did not close the handle. Windows refused to remove
the open database (WinError 32). The test now explicitly closes that connection;
the stale-data assertion and all other tests are unchanged. The next CI run
must verify the fix on native Windows.
