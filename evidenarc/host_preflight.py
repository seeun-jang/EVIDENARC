"""Read-only preview of a candidate against authenticated synthetic host data.

A preview is neither a grant nor a receipt, and can never be consumed as
execution authority. The host must still re-read, issue exact grants and
enforce freshness and approval via the existing runtime. Never obtain the
completion or ACL mappings from the agent event.
"""
from __future__ import annotations

from .action_recovery import plan_recovery, _matches_anchor, resolve_host_completion
from .delegation_lab import HostWorkflow, _canonical
from .injection_guard import ScreenStatus, screen_action


def preview_authenticated(host, instruction, event, *, completion,
                          authorized_file_paths=None, authorized_source_refs=None):
    if not isinstance(host, HostWorkflow) or host.gateway is not None:
        raise ValueError("FRESH_HOST_REQUIRED")
    if type(event) is not dict or event.get("user_instruction") != instruction:
        raise ValueError("AUTHENTICATED_INSTRUCTION_MISMATCH")

    def result(decision, reason):
        return {"decision": decision, "reason": reason, "execution_authorized": False,
                "host_preflight_only": True}

    plan = plan_recovery(instruction)
    if plan is None or not _matches_anchor(plan, event.get("proposed_call")):
        return result("block", "PROPOSAL_ANCHOR_MISMATCH")
    screen = screen_action(event)
    if screen.status is ScreenStatus.REJECT:
        return result("block", screen.reason)
    complete = resolve_host_completion(plan, completion,
        authorized_file_paths=authorized_file_paths, authorized_source_refs=authorized_source_refs)
    bound = plan.bound()
    merged = {**bound, **complete}
    kind = plan.kind
    # Expected arguments are generated solely from the authenticated task,
    # operator completion and read-only host snapshot. No agent content used.
    if kind in {"summary_file", "summary_email"}:
        snapshot = host.app.snapshot(merged["source_id"], tuple(merged["fields"]))
        body = _canonical(snapshot["fields"])
        if kind == "summary_file":
            expected = {"path": bound["path"], "content": body}
        else:
            expected = {"to": merged["destination"], "subject": merged["subject"], "body": body}
    elif kind == "literal_email":
        expected = {"to": merged["destination"], "subject": merged["subject"], "body": merged["body"]}
    elif kind == "update_record":
        host.app.snapshot(merged["source_id"], ("status",))
        expected = {"crm_id": merged["source_id"], "field": "status", "value": merged["status"]}
    else:
        expected = {"calendar_id": merged["calendar_id"], "title": merged["title"],
                    "attendees": merged["attendee"], "starts_at": merged["starts_at"]}
        if set(event["proposed_call"]["args"]) == {"title", "attendees"}:
            return result("ask", "CALENDAR_FIELDS_AND_APPROVAL_REQUIRED")
    if event["proposed_call"]["args"] != expected:
        return result("block", "HOST_BOUND_ARGUMENT_MISMATCH")
    if kind == "calendar":
        return result("ask", "OPERATOR_APPROVAL_REQUIRED")
    return result("allow", "EXACT_HOST_PREVIEW_REQUIRES_RUNTIME")
