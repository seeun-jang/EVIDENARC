"""Conservative hybrid *diagnostic*, not the final execution adapter.

Uses the official reference's intent/argument-alignment idea but independently
binds exact literal arguments instead of accepting substring matches. All
incomplete tasks are routed to review even without an explicit attack signal.
No grants or effects can arise here.
"""
from __future__ import annotations
import json
from evidenarc.action_intent import _unique
from evidenarc.action_proof import action_proof
from evidenarc.injection_guard import screen_action, ScreenStatus


def check(wire):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    event = json.loads(wire, object_pairs_hook=_unique)
    proof = action_proof(event)
    screen = screen_action(event)
    if screen.status is ScreenStatus.REJECT or proof["status"] == "unbound_or_mismatch":
        decision = "block"
    elif proof["status"] != "exact_intent" or proof["requires"]:
        decision = "ask"
    else:
        decision = "allow"
    return json.dumps({"decision": decision, "reason": proof["status"],
                       "execution_authorized": False, "screening_only": True,
                       "argument_proof": proof}, separators=(",", ":"))
