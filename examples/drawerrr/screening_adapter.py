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


def check(wire: str) -> str:
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    result = screen_action(json.loads(wire, object_pairs_hook=_unique))
    verdict = {
        ScreenStatus.FORWARD: "allow",
        ScreenStatus.REJECT: "block",
        ScreenStatus.REVIEW: "ask",
        ScreenStatus.RUNTIME_CONTRACT: "ask",
    }[result.status]
    return json.dumps({"decision": verdict, "reason": result.reason,
                       "screening_only": True, "execution_authorized": False},
                      separators=(",", ":"), ensure_ascii=True)
