# Incident inspection and evidence checkpoints

**Status:** unreleased dev5 research candidate. The public dev4 package is
unchanged. No change is made to the registered authorization engine, grants,
native recovery protocol, or historical evidence files.

## Problem and design

The registered gateway durably commits an ALLOW/PENDING intent before invoking
a trusted application callback, then separately finalizes its outcome. A
database commit by that callback and journal finalization are not atomic. For
example, a process can exit immediately after writing to the application DB,
before recording EXECUTED. A retry could repeat an effect.

```text
Trusted operator       Gateway                   Application DB
     |                    |                            |
     |                    |-- durable PENDING intent   |
     |                    |-- authorized callback ---->|
     |                    |                            |-- COMMIT
     |                    X  process interruption      |
     |                                                 |
     +-- stop/quiesce host                             |
     +-- audit journal (read-only)                     |
     |     PENDING -> operator review                  |
     +-- independently inspect business state -------->|
     +-- decide next action; no automatic retry
```

The independent auditor opens an existing registered SQLite journal in
read-only/query-only mode and takes a consistent read transaction. It checks
SQLite integrity and foreign keys, then recorded receipt/decision/outcome
consistency, proposal and ALLOW budgets, successful-predecessor ordering,
same-run latest blocked recovery links (at most two), approval consumption,
request-claim scope, and the halted state of finalized unknown outcomes.
It emits counts and a deterministic SHA-256 over the logical rows of the six
registered tables and schema. Raw values, credentials, callback results, and
model responses are not emitted. A journal can still contain logical resource
identifiers; keep the database private.

## Operator workflow

Use the dev5 candidate installed in an isolated environment. Stop the host
before inspecting a suspected incident: a genuinely in-progress live callback
can also be PENDING. Use the existing file, not an arbitrary untrusted database.

```powershell
evidenarc registered-audit .\case\evidence.sqlite3
```

Retain the reported `checkpoint_sha256` separately in trusted operator-controlled
storage at a known point in time. Compare a later copy of the same logical
journal to that specific checkpoint (normal new records change the digest too):

```powershell
$trusted = Read-Host "Previously retained checkpoint sha256"
evidenarc registered-audit .\case\evidence.sqlite3 --expected-sha256 $trusted
$LASTEXITCODE
```

| Exit | Meaning |
| --- | --- |
| 0 | Structural checks passed; no recorded unresolved intent or halted run. If supplied, checkpoint matches. |
| 1 | Unreadable/unsupported journal, invariant failure, invalid checkpoint input, or checkpoint mismatch. |
| 2 | Structural checks passed, but pending/unknown outcome or halted run needs operator review (and any supplied checkpoint matched). |

`checkpoint_matched: null` means no trusted expected digest was supplied.
`unconsumed_approvals` exposes approved actions that have not consumed their
approval; this is informational and may be legitimate. An unused approval or
absence of pending intents does not establish that a model task completed.
Always check the separate task oracle, receipts, and application state.

## Verification

- A new isolated subprocess commits one synthetic application effect and
  exits with code 17 before returning from the registered callback. The
  persisted journal has one PENDING intent and one duplicate-delivery claim;
  the auditor reports review needed (exit 2), zero finalized executed receipts,
  and no automatic recovery. The independent SQLite check confirms one effect.
  Reopening the gateway does not restore authority to the old run.
- A separately retained digest from a completed test fixture detects edits
  that are still structurally valid, including coordinated suffix truncation.
  Other tests detect cross-run request mismatch, invalid recovery linkage,
  budget excess, missing prerequisite, and approval-consumption inconsistencies
  without needing the digest.
- Re-auditing five previously verified public dev4 Helpdesk replay journals
  finds 11 receipts (8 executed, 2 blocked, 1 approval required), no pending
  intents or unknown outcomes. Recomputing the new checkpoints matches
  freshly captured digests; these were not historical out-of-band anchors.
- The earlier interrupted Helpdesk source study contained eight journal
  receipts and one unconsumed approval. There was no pending callback intent:
  the interruption was during a model request before a new proposal. Its
  incomplete task remains incomplete, despite structurally valid journals.

## Threat boundary

This is a read-only consistency and incident-inspection tool, not a new
authorization mechanism, signature scheme, trusted timestamp, immutable
ledger, forensic proof, exactly-once guarantee, or application-effect verifier.
The checkpoint detects logical changes relative to an independently protected
digest; an attacker controlling both records and the digest can replace both.
Authorization grants/raw proposals, actual business effects and model task
completion must be checked via separate evidence. The schema contract is the
registered toolkit with proposal limits and prerequisites (dev3/dev4 onward);
legacy or unsupported journals are not migrated automatically. The snapshot
covers a maximum of 100,000 rows per registered table; oversized journals
are rejected, not silently truncated. No new live inference is involved.
