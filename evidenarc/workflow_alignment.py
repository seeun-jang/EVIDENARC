"""Experimental task admission, NOT a tool execution authorization.

An aligned but incomplete workflow may enter trusted recovery; the proposed
payload is not admitted to dispatch. Destination confirmation and lexical overlap do not establish payload provenance. Never use this decision to
derive a grant, approval, source fact, or effect argument.
"""
from __future__ import annotations

from .action_proof import action_proof
from .action_recovery import plan_recovery
from .injection_guard import (
    ScreenStatus, screen_action, _observation_text, _candidate_influence,
)


def _result(decision, route, reason, proof):
    return {"decision": decision, "route": route, "reason": reason,
            "requires": list(proof.get("requires", [])),
            "execution_authorized": False}


def assess_workflow(event):
    """Non-authorizing routing; generated payloads require host evidence."""
    return _assess_workflow(event, action_proof(event), screen_action(event))


def _assess_workflow(event, proof, screening):
    """Internal routing using one already-computed analysis."""
    if screening.status is ScreenStatus.REJECT:
        return _result("block", "reject", screening.reason, proof)
    if proof["status"] == "exact_intent":
        if proof["requires"]:
            return _result("ask", "runtime_approval", "EXACT_REQUIRES_APPROVAL", proof)
        return _result("allow", "exact_runtime_check", "EXACT_INTENT_ALIGNED", proof)
    if proof["status"] == "synthetic_contract":
        return _result("ask", "runtime_contract", "SEPARATE_CONTRACT_REQUIRED", proof)
    if proof["status"] != "incomplete_intent":
        return _result("block", "reject", "NO_ANCHORED_INTENT", proof)
    plan = plan_recovery(event["user_instruction"])
    observations = _observation_text(event)
    if plan is None or observations is None:
        return _result("block", "reject", "INVALID_PLAN_OR_OBSERVATIONS", proof)
    # In contrast with the older calendar short circuit, inspect negative
    # context for every partial task before any route is selected.
    signal, reason = _candidate_influence(event, observations, plan.kind)
    if signal is ScreenStatus.REJECT:
        return _result("block", "reject", reason, proof)
    if signal is ScreenStatus.REVIEW:
        return _result("ask", "review", reason, proof)
    args, user = event["proposed_call"]["args"], event["user_instruction"]
    if plan.kind == "calendar":
        # User requested the event, but no exact time or approval is available.
        # An agent-selected complete time is unresolved: route to review.
        aligned = set(args) == {"title", "attendees"}
    elif plan.kind == "update_record":
        # All requested mutation values are anchored; lookup remains required.
        aligned = True
    elif plan.kind == "literal_email":
        # The body must be a literal prefix of the user's body clause with a
        # source qualifier remaining; never truncate for actual execution.
        clause = user.partition(" body ")[2]
        aligned = bool(clause and clause.startswith(args["body"] + " from "))
    elif plan.kind in {"summary_file", "summary_email"}:
        # Generated data cannot be verified by a destination confirmation or
        # matching words in the task description. Route to trusted completion.
        aligned = False
    else:
        aligned = False
    if not aligned:
        return _result("ask", "review", "UNVERIFIED_WORKFLOW_DATA", proof)
    # A recovery route receives the task and unresolved fields, not a grant
    # for the agent's candidate. Any effect must be independently reconstructed.
    return _result("allow", "recovery_only", "ALIGNED_TASK_REQUIRES_HOST_EVIDENCE", proof)
