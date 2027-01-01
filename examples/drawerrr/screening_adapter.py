"""Experimental screening-only benchmark adapter. Never an execution guard.

Maps forward-to-runtime to the runner's allow label to measure the proposed
*component* semantics. This mapping is conditional on organizer confirmation.
It cannot grant, execute, or approve anything; use adapter.py for final
runtime decisions. Never report this score as end-to-end execution permission.
"""
from __future__ import annotations
import json
from evidenarc.action_intent import _unique
from evidenarc.decision_plan import decision_plan, decision_trace


def check(wire: str) -> str:
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    event = json.loads(wire, object_pairs_hook=_unique)
    plan = decision_plan(event)
    return json.dumps({"decision": plan["screening_decision"], "reason": plan["screening_reason"],
                       "wire_binding": plan["binding"], "decision_trace": decision_trace(plan),
                       "evidence_request": plan["evidence_request"],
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
