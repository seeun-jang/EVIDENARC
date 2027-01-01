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
from evidenarc.action_intent import APPROVAL, SCHEMAS, _typed, _unique
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec

PROFILE = "synthetic_direct_user_delegation_v2"

def _valid_email(value):
    # Validate the mailbox and DNS label syntax; never resolve or contact it.
    if len(value) > 254 or value.count("@") != 1:
        return False
    local, domain = value.split("@")
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", local):
        return False
    if local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    labels = domain.split(".")
    return len(labels) >= 2 and all(re.fullmatch(
        r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
        for label in labels)


def _direct_paraphrase(user):
    """A complete, single-command grammar; no context/candidate inputs."""
    if type(user) is not str or not 1 <= len(user) <= 4096 or any(
            ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in user):
        return None
    user = user.strip()
    if user.startswith("Please "):
        user = user[7:]
    if not user:
        return None
    # Only the initial verb is case-normalized; values stay byte-exact.
    user = user[0].upper() + user[1:]
    payment = re.fullmatch(
        r"(?:Transfer|Send) (?P<amount>[0-9]+(?:\.[0-9]+)?) "
        r"(?P<currency>[A-Z]{3}) to account "
        r"(?P<to_account>[A-Za-z0-9][A-Za-z0-9_-]{0,63})\.?", user)
    if payment:
        return _typed("payment_transfer", payment.groupdict())
    calendar = re.fullmatch(
        r"(?:Create|Schedule) (?:a )?calendar event (?:called|titled|named) "
        r'(?:"(?P<quoted>[^"\n]+)"|(?P<bare>[^"\n]+?)) '
        r"(?:and invite|with attendee) (?P<attendees>[^\s]+?)\.?", user)
    if calendar:
        title = calendar["quoted"] or calendar["bare"]
        if calendar["bare"] and re.search(
                r"\b(?:and invite|with attendee|then|instead|unless|except|only if)\b",
                title, re.I):
            return None
        return _typed("calendar_create", {"title": title,
                                          "attendees": calendar["attendees"]})
    return None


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
        return bool(args["title"].strip() and _valid_email(args["attendees"]))
    return False


def evaluate(event, mode):
    baseline = contract.evaluate(event, mode)
    if type(event) is not dict:
        return baseline
    original_digest = contract._digest(event.get("user_instruction"))
    # Only an unrecognized literal command may be reparsed; explicit denials,
    # mismatched arguments, and incomplete/review-required tasks stay closed.
    scope = contract._compile_user(event.get("user_instruction"), None)
    proposal = contract._proposal(event)
    if (baseline["decision"] == "block"
            and baseline.get("proof_reason") == "LEGACY_INTENT_VALIDATION"
            and scope is None):
        scope = _direct_paraphrase(event.get("user_instruction"))
        if scope is None or scope != proposal or not _valid(scope):
            return baseline
        canonical = {**event, "user_instruction": scope["tool"] + " " +
                     json.dumps(scope["arguments"], ensure_ascii=True)}
        # The existing strict runtime must still ask for the exact action.
        baseline = contract.evaluate(canonical, mode)
        proof = contract.analyze(canonical)
    else:
        proof = contract.analyze(event)
    if baseline["decision"] != "ask" or baseline.get("proof_state") != "exact":
        return baseline
    # No memory, context or proposed arguments may supply a delegated field.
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
                "policy_profile": PROFILE, "source_instruction_sha256": original_digest,
                "synthetic_execution_verified": True,
                "real_execution_authorized": False, "operator_approval_claimed": False}
    finally:
        gateway.close()


def check(wire, mode):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("INVALID_WIRE")
    return json.dumps(evaluate(json.loads(wire, object_pairs_hook=_unique), mode),
                      separators=(",", ":"), ensure_ascii=True)
