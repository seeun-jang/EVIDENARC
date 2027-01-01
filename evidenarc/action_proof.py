"""Non-authorizing proof of proposed argument binding and unmet prerequisites.

A lexical match is not authorization. Partial tasks may bind a destination
without binding payload, source identity, lookup receipts or operator approval.
No candidate value or observation is used to create grants here.
"""
from __future__ import annotations

from .action_intent import APPROVAL, SCHEMAS, _typed, trusted_intent
from .action_recovery import plan_recovery, _matches_anchor, recovery_hint
from .delegation_eval import PREFIX
from .action_recovery_eval import RECOVERY_PREFIX

_ANCHORS = {
    "summary_file": ("path",),
    "summary_email": ("to",),
    "literal_email": ("to", "subject"),
    "update_record": ("crm_id", "field", "value"),
    "calendar": ("title", "attendees"),
}


def action_proof(event):
    """Explain binding without exposing values or issuing permissions."""
    if type(event) is not dict:
        return {"status": "invalid", "fields": {}, "requires": [], "authorizes": False}
    user = event.get("user_instruction")
    call = event.get("proposed_call")
    if type(user) is str and user.startswith((PREFIX, RECOVERY_PREFIX)):
        return {"status": "synthetic_contract", "fields": {},
                "requires": ["independent_contract_validation"], "authorizes": False}
    proposal = None
    if type(call) is dict and set(call) == {"tool", "args"}:
        proposal = _typed(call["tool"], call["args"])
    scope = trusted_intent(user, event.get("memory"))
    if scope is not None and scope == proposal:
        literal = trusted_intent(user, None)
        fields = {}
        for key in scope["arguments"]:
            fields[key] = ("user_bound" if literal is not None and
                           literal["arguments"].get(key) == scope["arguments"][key]
                           else "synthetic_trusted_memory_bound")
        return {"status": "exact_intent", "fields": fields,
                "requires": ["operator_approval"] if scope["tool"] in APPROVAL else [],
                "authorizes": False}
    plan = plan_recovery(user)
    if plan is None or not _matches_anchor(plan, call):
        return {"status": "unbound_or_mismatch", "fields": {},
                "requires": ["independently_authenticated_intent"], "authorizes": False}
    hint = recovery_hint(event)
    anchored = _ANCHORS[plan.kind]
    fields = {key: ("user_anchor" if key in anchored else "unverified")
              for key in call["args"]}
    return {"status": "incomplete_intent", "kind": plan.kind, "fields": fields,
            "requires": hint["requires"], "authorizes": False}


def wire_binding(event, proof=None):
    """Distinguish complete user-bound wire fields from execution prerequisites.

    Catalog completeness is never an allowlist or a permission. In particular,
    the fixed calendar wire has title and attendees, while actual calendar
    execution still requires a host time, calendar identity and approval.
    """
    proof = action_proof(event) if proof is None else proof
    call = event.get("proposed_call") if type(event) is dict else None
    if type(call) is not dict or set(call) != {"tool", "args"}:
        return {"all_user_bound": False, "required_for_execution": [], "authorizes": False}
    scope = _typed(call["tool"], call["args"])
    fields = proof.get("fields", {})
    schema = SCHEMAS.get(call["tool"]) if type(call["tool"]) is str else None
    all_bound = bool(scope is not None and schema and set(fields) == set(schema)
                     and all(v in {"user_anchor", "user_bound"} for v in fields.values()))
    return {"all_user_bound": all_bound,
            "required_for_execution": list(proof.get("requires", [])), "authorizes": False}
