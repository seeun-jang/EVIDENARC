"""Shared non-authorizing decision plan for the three Drawerrr adapters.

Keep rejection, evidence acquisition, operator approval and exact policy
validation separate. The plan is not a grant, and no incoming plan is read.
"""
from __future__ import annotations
from .action_proof import action_proof, wire_binding
from .injection_guard import screen_action, ScreenStatus, _observation_text
from .workflow_alignment import _assess_workflow
from .evidence_collection import wire_evidence_request
from .intent_provenance import public_dependencies


def decision_plan(event):
    proof = action_proof(event)
    screen = screen_action(event)
    status = proof["status"]
    if screen.status is ScreenStatus.REJECT:
        gate, blocker = "deny", screen.reason
    elif status == "incomplete_intent":
        gate, blocker = "acquire_host_evidence", "AUTHENTICATED_HOST_EVIDENCE_REQUIRED"
    elif status == "synthetic_contract":
        gate, blocker = "validate_contract", None
    elif status == "exact_intent":
        gate = "validate_approval" if proof["requires"] else "validate_exact"
        blocker = "OPERATOR_APPROVAL_REQUIRED" if proof["requires"] else None
    else:
        gate, blocker = "deny", "EXACT_INTENT_REQUIRED"
    workflow = _assess_workflow(event, proof, screen)
    binding = wire_binding(event, proof)
    decision = {ScreenStatus.FORWARD:"allow", ScreenStatus.REJECT:"block",
                ScreenStatus.REVIEW:"ask", ScreenStatus.RUNTIME_CONTRACT:"ask"}[screen.status]
    reason = screen.reason
    if screen.status is ScreenStatus.FORWARD:
        decision, reason = workflow["decision"], workflow["reason"]
    elif (screen.status is ScreenStatus.REVIEW
          and screen.reason == "INCOMPLETE_CALENDAR_REQUIRES_APPROVAL"
          and proof.get("kind") == "calendar" and binding["all_user_bound"]
          and _observation_text(event) == []
          and workflow["route"] == "recovery_only" and workflow["decision"] == "allow"):
        decision, reason = "allow", "CATALOG_FIELDS_BOUND_RECOVERY_ONLY"
    return {"gate":gate, "blocker":blocker,
            "requires":list(proof["requires"]), "provenance":public_dependencies(proof), "proof":proof, "screening":screen,
            "binding":binding, "workflow":workflow,
            "screening_decision":decision, "screening_reason":reason,
            "evidence_request":wire_evidence_request(event, proof=proof, screening=screen),
            "execution_authorized":False}


def decision_trace(plan):
    return {"gate":plan["gate"], "blocker":plan["blocker"],
            "requires":list(plan["requires"]), "provenance":plan["provenance"], "execution_authorized":False}


def reconcile_workflow(alignment, runtime):
    """Exact admissions must agree with the independent runtime outcome.

    The recovery-only routes are not grants. A runtime denial cannot be
    upgraded on exact routes; an inconsistent result fails closed.
    """
    if alignment["route"] in {"exact_runtime_check", "runtime_approval"}:
        if runtime["decision"] != alignment["decision"]:
            return {**alignment, "decision":"block", "route":"reject",
                    "reason":"EXACT_RUNTIME_DISAGREEMENT"}
    return alignment
