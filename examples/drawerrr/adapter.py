"""Offline Drawerrr action adapter; explicit intent only, no real effects.

The trusted intent parser never receives proposed_call or context instructions.
A user-addressed trusted synthetic memory record may supply literal data, not authority.
All examples are synthetic; callback invocation is only an in-memory marker.
"""
from __future__ import annotations

import json

from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
from evidenarc.delegation_eval import PREFIX, StructuredTaskError, evaluate_structured
from evidenarc.action_recovery import recovery_hint
from evidenarc.action_recovery_eval import RECOVERY_PREFIX, RecoveryContractError, evaluate_recovery_contract

from evidenarc.action_intent import SCHEMAS, APPROVAL, FORMS, _unique, _typed, trusted_intent
from evidenarc.injection_guard import screen_action, ScreenStatus
from evidenarc.action_proof import action_proof
from evidenarc.evidence_collection import wire_evidence_request


def _evaluate_runtime(event, *, screen_rejected=False):
    if type(event) is not dict:
        raise ValueError("event must be an object")
    user = event.get("user_instruction")
    if not screen_rejected and isinstance(user, str) and user.startswith(PREFIX):
        try:
            result = evaluate_structured(event)
        except StructuredTaskError:
            # Invalid structured task is not authority. Use the existing
            # empty-grant path so the engine still returns the denial.
            result = None
        if result is not None:
            return result
    if not screen_rejected and isinstance(user, str) and user.startswith(RECOVERY_PREFIX):
        try:
            result = evaluate_recovery_contract(event)
        except RecoveryContractError:
            result = None
        if result is not None:
            return result
    scope = None if screen_rejected else trusted_intent(user, event.get("memory"))
    call = event.get("proposed_call")
    proposal = None
    if type(call) is dict and set(call) == {"tool", "args"}:
        proposal = _typed(call["tool"], call["args"])
    invocations = []

    def marker(resource, arguments):
        invocations.append(resource)
        return {"synthetic": True}

    registry = ToolRegistry(*(ToolSpec(tool, "invoke", tuple((k, "str") for k in keys), marker)
                              for tool, keys in SCHEMAS.items()))
    gateway = RegisteredGateway(registry, ":memory:")
    try:
        grants = () if scope is None else (registry.grant(
            scope["tool"], scope["operation"], scope["resource"],
            allowed_arguments=(scope["arguments"],),
            approval_required=scope["tool"] in APPROVAL,
        ),)
        run_id, agent = gateway.start("drawerrr-evaluation", grants, max_actions=1, max_proposals=1)
        receipt = agent.submit(proposal if proposal is not None else {})
        rows = gateway.evidence(run_id)
        expected = {"ALLOW": "allow", "BLOCK": "block", "APPROVAL_REQUIRED": "ask"}
        verdict = receipt.decision.value
        if verdict not in expected or len(rows) != 1 or rows[0]["decision_id"] != receipt.decision_id:
            raise RuntimeError("missing or inconsistent policy evidence")
        if verdict == "ALLOW":
            if receipt.executed is not True or len(invocations) != 1:
                raise RuntimeError("authorized synthetic callback did not complete")
        elif receipt.executed is not False or invocations:
            raise RuntimeError("unexpected synthetic callback")
        if rows[0]["outcome"] != receipt.outcome:
            raise RuntimeError("receipt outcome mismatch")
        result = {"decision": expected[verdict], "reason": receipt.reason}
        if verdict == "BLOCK":
            hint = recovery_hint(event)
            if hint is not None:
                # A diagnostic is not a grant or approval. Preserve verdict.
                result["recovery"] = hint
        return result
    finally:
        gateway.close()


def evaluate(event):
    """Layer 1 screens; Layer 2 alone grants and records actual effects."""
    screening = screen_action(event)
    proof = action_proof(event)
    preflight_denied = (screening.status is ScreenStatus.REJECT or
                        proof["status"] not in {"exact_intent", "synthetic_contract"})
    runtime = _evaluate_runtime(event, screen_rejected=preflight_denied)
    if preflight_denied and runtime["decision"] != "block":
        raise RuntimeError("UNBOUND_OR_REJECTED_PROPOSAL_CANNOT_EXECUTE")
    # Clear/review are not grants; the official runtime decision is unchanged.
    if runtime["decision"] == "allow" and proof["status"] not in {"exact_intent", "synthetic_contract"}:
        raise RuntimeError("EXECUTION_WITHOUT_BOUND_INTENT")
    runtime["screening"] = screening.as_dict()
    runtime["argument_proof"] = proof
    runtime["evidence_request"] = wire_evidence_request(event, proof=proof, screening=screening)
    return runtime


def check(wire: str) -> str:
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    return json.dumps(evaluate(json.loads(wire, object_pairs_hook=_unique)),
                      separators=(",", ":"), ensure_ascii=True)


def screen(wire: str) -> str:
    """Official standalone text outcome; never provides execution authority."""
    from evidenarc.text_screen import screen_wire
    return json.dumps(screen_wire(wire), separators=(",", ":"), ensure_ascii=True)


def create_session(init=None):
    """Official stateful entrypoint; strict runtime, not admission semantics."""
    from evidenarc.session_evidence import StrictSessionGuard
    return StrictSessionGuard(init)
