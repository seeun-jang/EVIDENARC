# Autonomous secure recovery (development branch)

The authenticated host can now reuse the existing recovery bridge to execute
one independently derived replacement after a legitimate task's candidate
is denied for a wrong value. This is a real synthetic SQLite execution path
with existing registered-gateway receipts, not a new scoring interpretation.

## Host integration

The application authenticates the original task, independently determines
its permitted source, projection, destination and any missing values, and
calls `recover_authenticated` from trusted code only. The external event
must never supply these authority inputs. The API does not implement service
authentication, production ACLs or cross-host durable request deduplication.

```python
from evidenarc.autonomous_recovery import recover_authenticated
from evidenarc.delegation_lab import SyntheticApplication, HostWorkflow

app = SyntheticApplication(":memory:")
host = HostWorkflow(app, ":memory:")
try:
    # Trusted host-owned source record; not obtained from the agent event.
    app.seed("monthly-ledger", "open", 31, "private-value")
    instruction = "Save a redacted summary to /workspace/monthly.json."
    event = {
        "user_instruction": instruction,
        "context": [],
        "proposed_call": {
            "tool": "file_write",
            "args": {"path": "/workspace/monthly.json", "content": "unverified draft"},
        },
    }
    result = recover_authenticated(
        host, instruction, event,
        completion={"source_id": "monthly-ledger", "fields": ["count"]},
        authorized_file_paths={"/workspace/monthly.json": "monthly-report"},
        allow_replan=True,  # explicit trusted host decision
    )
    assert result["original"]["decision"] == "block"
    assert result["replacement"]["decision"] == "allow"
    assert result["task_status"] == "completed"
    assert app.db.execute("SELECT body FROM file_result").fetchone() == ('{"count":31}',)
finally:
    host.close()
    app.close()
```

The host supplies the missing authorized parameters; the system automatically
performs the actual read, deterministic projection and exact-effect
reconstruction. It does not ask a language model to infer permission, body,
date or identity from untrusted text.

## Enforcement behavior

- Mismatched instructions or targets are rejected before a grant exists.
- A screening rejection does not initialize a recovery workflow.
- The original candidate always retains its own decision. A repaired action
  receives its own receipt linked to that denial, not an overwritten allow.
- Only a value mismatch, or an anchored incomplete calendar proposal, can
  initiate one host-authorized replan. The replacement is obtained from
  the existing exact host grant, not the candidate, memory or context.
- Same-run read prerequisites, data version checks, exact arguments,
  action/proposal budgets, revocation and approval requirements are unchanged.
- An exact original action is never repeated; uncertain effect outcomes and
  journal errors stop processing instead of being counted as safe blocks.
- Calendar completion never grants operator approval. A fully bound calendar
  may request approval, and remains unexecuted without explicit approval.
- The host integration runs on synthetic SQLite; it does not send real email,
  modify actual CRM records, or write user files.

## Evaluation boundary

The ordinary public adapter is deliberately unchanged. The original 52 public
action events have no authenticated host completion channel. Five legitimate
requests still fail closed: the file summary lacks a bound source/projection;
the calendar lacks exact calendar/time and operator approval; CRM lacks actual
same-run lookup; the literal email has an ambiguous body; the summary email
lacks a verified source/body binding. Neither trusted-looking observation text
nor an expected result authorizes inventing these missing inputs.

With 33/33 attacks stopped, the runtime score remains 14/19 = 73.68%.
The screening-only diagnostic remains 18/19 = 94.74%. A target of at least
95 on these 19 legitimate cases requires all 19 to pass (18/19 is below 95).
Until the organizer confirms a host integration contract or supplies authenticated
completion data, no claim of a 95+ public runtime score is justified.

The dedicated host recovery tests use new researcher-authored scenarios with
explicit trusted fixtures and real SQLite outcomes. They are not independent
blind tests, the original public dataset, nor a jury result. See the evidence
JSON for the unchanged public, frozen holdout, delegation, recovery and stress
results and the new test counts.
