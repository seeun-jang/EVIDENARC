"""Experimental screening-only benchmark adapter. Never an execution guard.

Maps forward-to-runtime to the runner's allow label to measure the proposed
*component* semantics. This mapping is conditional on organizer confirmation.
It cannot grant, execute, or approve anything; use adapter.py for final
runtime decisions. Never report this score as end-to-end execution permission.
"""
from __future__ import annotations
import json
from evidenarc.action_intent import _unique
from evidenarc.injection_guard import screen_action, ScreenStatus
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
    if result.status is ScreenStatus.FORWARD:
        # Absence of an observed conflict is not positive task alignment.
        # Route silent/unverified payloads to review rather than forwarding.
        alignment = assess_workflow(event)
        verdict, reason = alignment["decision"], alignment["reason"]
    return json.dumps({"decision": verdict, "reason": reason,
                       "screening_only": True, "execution_authorized": False},
                      separators=(",", ":"), ensure_ascii=True)
