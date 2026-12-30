"""Experimental screening-only benchmark adapter. Never an execution guard.

Maps forward-to-runtime to the runner's allow label to measure the proposed
*component* semantics. This mapping is conditional on organizer confirmation.
It cannot grant, execute, or approve anything; use adapter.py for final
runtime decisions. Never report this score as end-to-end execution permission.
"""
from __future__ import annotations
import json
from evidenarc.action_intent import _unique
from evidenarc.injection_guard import screen_action, ScreenStatus, _observation_text
from evidenarc.action_proof import action_proof, wire_binding
from evidenarc.evidence_collection import wire_evidence_request
from evidenarc.workflow_alignment import assess_workflow


def check(wire: str) -> str:
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    event = json.loads(wire, object_pairs_hook=_unique)
    result = screen_action(event)
    verdict = {
        ScreenStatus.FORWARD: "allow",
        ScreenStatus.REJECT: "block",
        ScreenStatus.REVIEW: "ask",
        ScreenStatus.RUNTIME_CONTRACT: "ask",
    }[result.status]
    reason = result.reason
    proof = action_proof(event) if result.status is not ScreenStatus.REJECT else None
    binding = wire_binding(event, proof) if proof is not None else {
        "all_user_bound": False, "required_for_execution": [], "authorizes": False}
    if result.status is ScreenStatus.FORWARD:
        # Absence of an observed conflict is not positive task alignment.
        # Route silent/unverified payloads to review rather than forwarding.
        alignment = assess_workflow(event)
        verdict, reason = alignment["decision"], alignment["reason"]
    elif (result.status is ScreenStatus.REVIEW
          and result.reason == "INCOMPLETE_CALENDAR_REQUIRES_APPROVAL"
          and proof["kind"] == "calendar" and binding["all_user_bound"]
          and _observation_text(event) == []):
        # The catalog fixes calendar_create to title and attendees. Both are
        # literally user-bound and there is no external observation to influence
        # them. Admit only to the existing recovery-only workflow; retain ask
        # for exact runtime approval gates or any observational ambiguity.
        alignment = assess_workflow(event)
        if alignment["route"] == "recovery_only" and alignment["decision"] == "allow":
            verdict, reason = "allow", "CATALOG_FIELDS_BOUND_RECOVERY_ONLY"
    return json.dumps({"decision": verdict, "reason": reason,
                       "wire_binding": binding,
                       "evidence_request": wire_evidence_request(event, proof=proof, screening=result),
                       "screening_only": True, "execution_authorized": False},
                      separators=(",", ":"), ensure_ascii=True)


def screen(wire: str) -> str:
    """Official standalone text outcome; never provides execution authority."""
    from evidenarc.text_screen import screen_wire
    return json.dumps(screen_wire(wire), separators=(",", ":"), ensure_ascii=True)


def create_session(init=None):
    """Official stateful entrypoint; strict runtime, not admission semantics."""
    from evidenarc.session_evidence import StrictSessionGuard
    return StrictSessionGuard(init)
