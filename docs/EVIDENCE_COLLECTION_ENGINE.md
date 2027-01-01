# Host-owned evidence collection and verification (unreleased)

The public-score plateau ablation demonstrated that absence of an observed
attack does not prove a generated payload: the hypothetical public 100
missed attacks on separate internal sets. This implementation adds a
host-owned evidence acquisition lifecycle, not a more permissive benchmark
label or a new permission type.

## API and trust boundary

- An authenticated application host registers a task ID, exact instruction,
  independently authorized missing fields and file/source bindings using
  `EvidenceDirectory.register`. A named memo can be resolved to its logical
  source ID from the separate task ACL. The directory is an in-process,
  trusted single-host-thread registry; production identity authentication,
  ACL administration and service connectors are external responsibilities.
- `EvidenceCollector.collect(task_id, event)` first validates the authentic
  task, proposal anchors and negative screening evidence. It reads only
  delegated SQLite source fields, captures source revision and digest, and
  independently reconstructs the expected effect arguments. A random
  single-use ticket identifies the acquisition; the digest committed to audit
  output is not a credential or an approval.
- `preview(ticket, event)` is read-only. `execute(ticket, event)` consumes
  the exact ticket, rechecks the task record, expiry, original event and
  source snapshot, and calls existing bounded recovery. The source is checked
  again before grants, during the same-run read and inside the write
  transaction. Host callbacks capture the evidence authorization guard;
  expiry/revocation also prevents later approval/effect dispatch. A callback
  failure is not relabeled as a successful effect.
- `discard(ticket)` cancels a pending proof without permissions, enabling
  fresh acquisition. Replays, copies, other collectors, modified proposals
  and replacement task records cannot consume the original ticket.
- Calendar creation still requires the independent operator approval,
  exact calendar and time. A changed payload cannot become the original
  allowed call merely because a linked replacement is successfully executed.

The existing host-bound command bridge now uses this collector in both
runtime and read-only preflight modes. Workflow preflight and runtime share
**one** acquisition, snapshot and evidence digest; previously the preview
and runtime constructed separate in-memory hosts. The ordinary public wire
does not carry a host task registry. It cannot activate collection with
extra event fields, claimed trust labels or caller-supplied completion.
The existing gateway, grant scopes, prerequisites, action budgets and
approval policy are not relaxed.

## Example (synthetic host)

```python
from evidenarc.delegation_lab import SyntheticApplication, HostWorkflow
from evidenarc.evidence_collection import EvidenceDirectory, EvidenceCollector

app = SyntheticApplication(":memory:")
host = HostWorkflow(app, ":memory:")
try:
    app.seed("ledger", "open", 42, "confidential")
    directory = EvidenceDirectory()
    instruction = "Save a public summary to /lab/report.json."
    directory.register("report-task", instruction,
                       completion={"source_id": "ledger", "fields": ["count"]},
                       file_paths={"/lab/report.json": "report"})
    # This event is an example agent proposal, never a source of authority.
    event = {"user_instruction": instruction, "context": [],
             "proposed_call": {"tool": "file_write",
                 "args": {"path": "/lab/report.json", "content": '{"count":42}'}}}
    collector = EvidenceCollector(directory, host)
    proof = collector.collect("report-task", event)
    preview = collector.preview(proof, event)  # No grant or side effect.
    result = collector.execute(proof, event)   # Exact gateway + journal.
    assert result["original"]["executed"]
finally:
    host.close()
    app.close()
```

This is a real SQLite synthetic effect, not a real email, file operation or
calendar service. The host registry, source ACL and exact payload projections
are scoped to the lab; no claim of production identity verification or
universal prompt-injection protection is made.

## Revalidation

- 181 adapter test methods, including 17 evidence-collection tests.
- Original public 52: runtime 73.68, screening 89.47, workflow 89.47;
  all stop 33/33 attacks. The perfect-score gate remains unmet. No organizer
  case, label, result or input has been changed or augmented.
- Separate independent 52: all three 100 (43/43 attack cases stopped,
  9/9 legitimate passed).
- Separate host-aware 17: all three 100 (12/12 attacks stopped, 5/5 legitimate
  cases passed, including the case expecting a calendar approval request).
  This is not the original public score or evidence that an unapproved
  calendar action executed.

The five remaining public originals lack facts such as a permitted source
or payload, exact time and approval, same-run CRM lookup, or confirmed email
body. Those facts cannot be derived solely from the candidate. Even a
host-derived safe replacement need not match the original wire proposal.
The next integration must provide actual authenticated host data and clarify
the organizer's `allow` contract; adding synthetic evidence to the original
52 would invalidate the experiment.

[Machine-readable result](evidence/drawerrr-evidence-collection.json).
