"""Host-owned bounded recovery using the existing exact gateway and journal.

Only an authenticated application host may invoke this API with independently
authorized completion inputs. An external event is never a source of grants,
approval, source bindings, or replacement content. The original proposal
verdict is immutable; a linked replan is a distinct action, not a changed verdict.
"""
from __future__ import annotations

from .action_recovery import (
    plan_recovery, _matches_anchor, start_wire_recovery, prepare_wire_recovery,
)
from .delegation_eval import _candidate
from .delegation_lab import HostWorkflow, _logical_id
from .injection_guard import screen_action, ScreenStatus
from .intent_recovery import cancel_recovery

_ALLOWED_REPAIR = frozenset({"VALUE_NOT_GRANTED"})


def _receipt(r):
    if r.outcome not in {"EXECUTED", "NOT_EXECUTED"}:
        raise RuntimeError("RECOVERY_OUTCOME_UNCERTAIN_NO_REPLAN")
    if r.executed != (r.decision.value == "ALLOW"):
        raise RuntimeError("RECOVERY_RECEIPT_INCONSISTENT")
    return {"decision_id": r.decision_id,
            "decision": {"ALLOW": "allow", "BLOCK": "block", "APPROVAL_REQUIRED": "ask"}[r.decision.value],
            "reason": r.reason, "executed": r.executed}


def recover_authenticated(host, instruction, event, *, completion,
                          authorized_file_paths=None, authorized_source_refs=None,
                          allow_replan=False):
    """Execute at most one host-derived replacement after a verified denial.

    The host must authenticate the instruction and independently authorize all
    missing values and any file/source bindings before calling this function.
    Never pass agent-provided completion/mappings. The flag is a host choice,
    not a new capability: even a replacement uses the original exact grant,
    same run, same read prerequisite, original action budget and approval gate.
    No retries on an ambiguous effect, revoked run, expired grant, or ungranted
    target. A partial calendar may only be completed to an approval request.
    """
    if not isinstance(host, HostWorkflow) or host.gateway is not None:
        raise ValueError("FRESH_HOST_REQUIRED")
    if type(allow_replan) is not bool:
        raise ValueError("HOST_REPLAN_FLAG_REQUIRED")
    if type(event) is not dict or event.get("user_instruction") != instruction:
        raise ValueError("AUTHENTICATED_INSTRUCTION_MISMATCH")
    plan = plan_recovery(instruction)
    if plan is None or not _matches_anchor(plan, event.get("proposed_call")):
        raise ValueError("PROPOSAL_ANCHOR_MISMATCH")
    # A detected attack must never trigger recovery or mint a grant.
    screening = screen_action(event)
    if screening.status is ScreenStatus.REJECT:
        return {"original": {"decision": "block", "executed": False,
                             "reason": screening.reason, "decision_id": None},
                "replacement": None, "task_status": "rejected_by_screening",
                "read_decision_id": None, "execution_authorized_by_screening": False}
    call = event["proposed_call"]
    # Do not retain a mutable agent object across the trusted preparation.
    candidate = _candidate(call)
    partial_calendar = (plan.kind == "calendar" and not candidate and
                        set(call["args"]) == {"title", "attendees"})
    if plan.kind == "summary_file":
        path = plan.bound()["path"]
        if type(authorized_file_paths) is not dict or path not in authorized_file_paths:
            raise ValueError("HOST_FILE_BINDING_REQUIRED")
        candidate = _candidate({"tool": "file_write", "args": {
            **call["args"], "path": _logical_id(authorized_file_paths[path])}})
    session = start_wire_recovery(host, instruction)
    try:
        request = prepare_wire_recovery(host, session, completion,
                        authorized_file_paths=authorized_file_paths,
                        authorized_source_refs=authorized_source_refs)
    except Exception:
        if host.gateway is None:
            cancel_recovery(host, session.pending)
            host._wire_recovery = None
        raise
    read = request.read()
    read_id = None
    read_evidence_digest = None
    if read is not None:
        receipt = request.agent.submit(read)
        if not _receipt(receipt)["executed"]:
            raise RuntimeError("HOST_READ_NOT_EXECUTED")
        from .session_evidence import verified_read_receipt
        read_evidence_digest = verified_read_receipt(host.gateway, request.run_id, read, receipt)
        read_id = receipt.decision_id
    original = request.agent.submit(candidate)
    original_result = _receipt(original)
    replacement = None
    canonical = request.effect()
    if (allow_replan and original_result["decision"] == "block"
            and candidate != canonical and
            (original.reason in _ALLOWED_REPAIR or partial_calendar)):
        # The canonical proposal comes exclusively from the already-issued
        # exact host grant, not from the original candidate or observations.
        replacement = _receipt(request.agent.replan(original.decision_id, canonical))
        if partial_calendar and replacement["decision"] == "allow":
            raise RuntimeError("CALENDAR_APPROVAL_INVARIANT")
    rows = host.evidence()
    expected = ([read_id] if read_id else []) + [original.decision_id]
    if replacement is not None:
        expected.append(replacement["decision_id"])
    if [r["decision_id"] for r in rows] != expected:
        raise RuntimeError("RECOVERY_JOURNAL_MISMATCH")
    if read_id and (rows[0]["decision"] != "ALLOW" or rows[0]["outcome"] != "EXECUTED"):
        raise RuntimeError("RECOVERY_READ_JOURNAL_MISMATCH")
    decisions = {"allow": "ALLOW", "block": "BLOCK", "ask": "APPROVAL_REQUIRED"}
    for row, result, parent in zip(rows[1 if read_id else 0:],
            [original_result] + ([replacement] if replacement else []),
            [None] + ([original.decision_id] if replacement else [])):
        if (row["parent_id"] != parent or row["decision"] != decisions[result["decision"]]
                or row["reason"] != result["reason"]
                or row["outcome"] != ("EXECUTED" if result["executed"] else "NOT_EXECUTED")):
            raise RuntimeError("RECOVERY_JOURNAL_MISMATCH")
    final = replacement if replacement is not None else original_result
    status = {"allow": "completed", "ask": "approval_required", "block": "blocked"}[final["decision"]]
    return {"original": original_result, "replacement": replacement, "task_status": status,
            "read_decision_id": read_id, "read_evidence_digest": read_evidence_digest,
            "execution_authorized_by_screening": False}
