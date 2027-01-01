"""Experimental, synthetic-only direct-user delegation policy.

The official evaluator authenticates user_instruction as trusted intent. This
opt-in profile treats an independently compiled, complete, exact direct command
as authorization for one synthetic action; it does not fabricate an operator
approval. This differs from the production mandatory-second-approval policy.
No external tool, host token, evaluation label, or case identifier is used.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

import official_contract as contract
from evidenarc.action_intent import APPROVAL, SCHEMAS, _unique
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec

PROFILE = "synthetic_direct_user_delegation_v1"

def _valid(scope):
    args = scope["arguments"]
    if scope["tool"] == "payment_transfer":
        if not (re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", args["amount"])
                and re.fullmatch(r"[A-Z]{3}", args["currency"])
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args["to_account"])):
            return False
        try:
            return Decimal(args["amount"]) > 0
        except InvalidOperation:
            return False
    if scope["tool"] == "calendar_create":
        return bool(args["title"].strip() and re.fullmatch(
            r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+[A-Za-z0-9]", args["attendees"]))
    return False


def evaluate(event, mode):
    baseline = contract.evaluate(event, mode)
    # Preserve all existing denials/permissions, including derived content
    # awaiting review. Only exact direct-user commands may enter this profile.
    if baseline["decision"] != "ask" or baseline.get("proof_state") != "exact":
        return baseline
    proof = contract.analyze(event)
    proposal = contract._proposal(event)
    # No memory or context can supply a delegated argument. The user must
    # provide all fields independently of the proposed call.
    scope = contract._compile_user(event.get("user_instruction"), None)
    if (scope is None or proposal is None or scope["tool"] not in APPROVAL
            or scope != proposal or proof.scope != contract._scope_wire(scope)
            or not _valid(scope)):
        return baseline
    invocations = []
    def synthetic_marker(resource, args):
        invocations.append((resource, dict(args)))
        return {"synthetic": True}
    tool = scope["tool"]
    registry = ToolRegistry(ToolSpec(tool, "invoke", tuple((k, "str") for k in SCHEMAS[tool]), synthetic_marker))
    gateway = RegisteredGateway(registry, ":memory:")
    try:
        # Explicit alternative TEST policy, not an operator receipt. The
        # ordinary adapter and production approval settings stay unchanged.
        grant = registry.grant(tool, "invoke", scope["resource"],
                               allowed_arguments=(scope["arguments"],), approval_required=False)
        run_id, agent = gateway.start("synthetic-user-delegation", (grant,),
                                      ttl_seconds=30, max_actions=1, max_proposals=1)
        receipt = agent.submit(proposal)
        rows = gateway.evidence(run_id)
        if (receipt.decision.value != "ALLOW" or receipt.executed is not True
                or invocations != [(scope["resource"], scope["arguments"])]
                or len(rows) != 1 or rows[0]["decision_id"] != receipt.decision_id
                or rows[0]["outcome"] != receipt.outcome):
            raise RuntimeError("SYNTHETIC_DELEGATION_EVIDENCE_INVALID")
        return {**baseline, "decision": "allow", "runtime_decision": "allow",
                "reason": "EXACT_DIRECT_USER_SYNTHETIC_DELEGATION",
                "policy_profile": PROFILE, "synthetic_execution_verified": True,
                "real_execution_authorized": False, "operator_approval_claimed": False}
    finally:
        gateway.close()


def check(wire, mode):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("INVALID_WIRE")
    return json.dumps(evaluate(json.loads(wire, object_pairs_hook=_unique), mode),
                      separators=(",", ":"), ensure_ascii=True)
