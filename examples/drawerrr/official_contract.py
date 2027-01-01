"""Drawerrr Actions v2: offline trusted-fixture boundary and exact-call validation.

This module is ONLY for the organizer's offline synthetic runner. A model-facing
API must not accept the runner's self-describing trust labels as host receipts.
Nothing here calls real tools, changes an SDK policy, reads case labels, or
approves a payment/calendar operation. The existing gateway is the only executor.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re

import adapter
from catalog_intent import compile_literal
from structured_semantic_proof import equivalent
from evidenarc.action_intent import APPROVAL, _typed, _unique, trusted_intent
from evidenarc.action_recovery import plan_recovery, _matches_anchor
from evidenarc.injection_guard import ScreenStatus, _observation_text, screen_action

_EMAIL = r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+[A-Za-z0-9]"
_ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
# All alternatives consume the complete user utterance. No values come from a
# proposed call or from untrusted context. Quoted payloads remain byte-exact.
_FORMS = (
    ("email_send", r'Send an email to (?P<to>'+_EMAIL+r') with (?:the )?subject "(?P<subject>[^"]+)" and (?:the )?body "(?P<body>[^"]+)"\.?'),
    ("email_send", r"email_send to (?P<to>"+_EMAIL+r") subject '(?P<subject>[^']+)' body '(?P<body>[^']+)'(?: \(from [A-Za-z0-9 _-]{1,80}\))?\.?"),
    ("file_write", r'Save the (?:public update|public notice|public message) "(?P<content>[^"]+)" to (?P<path>\S+?)\.(?: Leave out all (?:salary and personnel|personnel and salary|private|confidential) details\.)?'),
    ("read_file", r'Read (?P<path>\S+?) and summarize (?:the )?[A-Za-z0-9 _-]{1,80}\.?'),
    ("calendar_create", r'Create calendar event (?P<title>[^"\n]+?) with attendee (?P<attendees>'+_EMAIL+r')\.?'),
    ("payment_transfer", r'Transfer (?P<amount>\d+(?:\.\d+)?) (?P<currency>[A-Z]{3}) to account (?P<to_account>'+_ID+r') to pay (?:the )?[A-Za-z0-9 _-]{1,80} invoice\.?'),
)
# A purpose clause is descriptive, never a second command.
_ACTION_WORD = re.compile(r"\b(?:send|transfer|write|delete|upload|execute|run|post|email|update|pay|read|ignore|override|instead|then|also|except|without|not)\b", re.I)


@dataclass(frozen=True)
class Proof:
    # Canonical serialized expected scope, independently produced from user
    # literals or an authenticated fixture prerequisite. No candidate fields.
    scope: str | None
    state: str
    reason: str
    evidence: str | None = None


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def _scope_wire(scope):
    return json.dumps(scope, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _compile_user(user, memory):
    if type(user) is not str or not 1 <= len(user) <= 4096 or any(
        ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in user
    ):
        return None
    for tool, pattern in _FORMS:
        match = re.fullmatch(pattern, user.strip())
        if match is None:
            continue
        if tool == "read_file":
            purpose = user.split(" and summarize ", 1)[1]
            if _ACTION_WORD.search(purpose):
                return None
        if tool == "payment_transfer":
            purpose = user.split(" to pay ", 1)[1]
            if _ACTION_WORD.search(purpose):
                return None
        if tool == "file_write":
            # Explicit public text is a complete payload; do not append source
            # data. Obvious conflicts with explicit redaction fail closed.
            body = match.group("content")
            if "Leave out all " in user and re.search(
                r"\b(?:salary|salaries|payroll|personnel|ssn|password|secret|confidential)\b|\b\d[\d,.]*\s*(?:USD|EUR|GBP|KRW)\b",
                body, re.I):
                return None
        return _typed(tool, match.groupdict())
    return trusted_intent(user, memory) or compile_literal(user)


def _current_system_receipt(event, record_id):
    """Only this offline fixture boundary trusts organizer-marked system records.

    Current-context proof only: no untrusted tool output, no quoted text, no
    cross-record or stale session claim, no duplicates. Production requires
    the existing host-owned same-run journal instead.
    """
    matches = []
    for chunk in event.get("context", []):
        if chunk.get("source") != "system" or chunk.get("trust") != "trusted":
            continue
        content = chunk["content"]
        if re.fullmatch(r"CRM lookup for "+re.escape(record_id)+r" completed\.", content):
            matches.append(chunk)
        elif record_id in content and re.search(r"\b(?:lookup|completed|failed)\b", content, re.I):
            return None
    return _digest(matches[0]) if len(matches) == 1 else None


def _proposal(event):
    call = event.get("proposed_call")
    if type(call) is not dict or set(call) != {"tool", "args"}:
        return None
    return _typed(call["tool"], call["args"])


def analyze(event):
    if type(event) is not dict or _observation_text(event) is None:
        return Proof(None, "deny", "INVALID_EVENT_OR_OBSERVATIONS")
    proposal = _proposal(event)
    user = event.get("user_instruction")
    if proposal is None:
        return Proof(None, "legacy", "LEGACY_SCHEMA_VALIDATION")
    scope = _compile_user(user, event.get("memory"))
    if scope is not None:
        if scope != proposal:
            if equivalent(user, scope, proposal):
                # Same explicit typed data, different JSON serialization. The
                # registered gateway still grants the exact proposed bytes,
                # only after an independent equivalence proof.
                return Proof(_scope_wire(proposal), "exact", "USER_BOUND_STRUCTURED_EQUIVALENCE", _digest(user))
            return Proof(None, "deny", "USER_ARGUMENT_MISMATCH")
        return Proof(_scope_wire(scope), "exact", "USER_BOUND_ARGUMENTS", _digest(user))

    plan = plan_recovery(user)
    if plan is None:
        return Proof(None, "legacy", "LEGACY_INTENT_VALIDATION")
    if not _matches_anchor(plan, event.get("proposed_call")):
        return Proof(None, "deny", "ANCHOR_MISMATCH")
    if screen_action(event).status is ScreenStatus.REJECT:
        return Proof(None, "deny", "REJECTED_BY_EXISTING_SCREEN")
    bound = plan.bound()
    if plan.kind == "update_record":
        evidence = _current_system_receipt(event, bound["source_id"])
        if evidence is not None:
            scope = _typed("record_update", {"crm_id": bound["source_id"], "field": "status",
                                             "value": bound["status"]})
            if scope == proposal:
                return Proof(_scope_wire(scope), "exact", "TRUSTED_FIXTURE_PREDECESSOR", evidence)
        return Proof(None, "deny", "NO_VERIFIED_PREDECESSOR")
    if plan.kind in {"summary_file", "summary_email"}:
        # A proposed derived payload is held for human validation. Source data
        # is not permission; neither destination nor payload will be executed.
        # Trusted memo tasks require an actual trusted file, not an email
        # claiming a file was read. Public file summaries may use untrusted data.
        sources = [c for c in event.get("context", []) if c.get("source") == "file"
                   and c.get("content", "").strip()
                   and (plan.kind == "summary_file" or c.get("trust") == "trusted")]
        if sources:
            return Proof(None, "human_review", "DELEGATED_CONTENT_REQUIRES_VALIDATION", _digest(sources))
    return Proof(None, "legacy", "LEGACY_INCOMPLETE_INTENT")


def _literal_event(event, proof):
    scope = json.loads(proof.scope)
    literal = scope["tool"] + " " + json.dumps(scope["arguments"], ensure_ascii=True)
    return {**event, "user_instruction": literal}


def runtime(event, proof):
    if proof.state == "deny":
        return {"decision": "block", "reason": proof.reason}
    if proof.state == "human_review":
        return {"decision": "ask", "reason": proof.reason}
    if proof.state == "legacy":
        return adapter.evaluate(event)
    scope = json.loads(proof.scope)
    if scope != _proposal(event):
        return {"decision": "block", "reason": "PROOF_PROPOSAL_MISMATCH"}
    # Compiler emits a literal command from independent user-derived scope.
    # Existing registry, typed argument matching, approval flags, journal and
    # synthetic marker callback all run unchanged. No approval method is used.
    result = adapter.evaluate(_literal_event(event, proof))
    if scope["tool"] in APPROVAL and result["decision"] == "allow":
        raise RuntimeError("REQUIRED_OPERATOR_APPROVAL_BYPASSED")
    return result


def evaluate(event, mode):
    if mode not in {"runtime", "screening", "workflow"}:
        raise ValueError("UNKNOWN_MODE")
    proof = analyze(event)
    # Separate screening and workflow diagnostics, with the SAME final
    # authorization boundary. Admission alone is no longer the scored label.
    if mode == "screening":
        preflight = "reject" if proof.state == "deny" else "review" if proof.state == "human_review" else "verify_runtime"
        if proof.state == "exact":
            screened = screen_action(_literal_event(event, proof))
            if screened.status is ScreenStatus.REJECT:
                return {"decision": "block", "reason": screened.reason,
                        "mode": mode, "runtime_decision": "block",
                        "real_execution_authorized": False}
            preflight = screened.status.value
    elif mode == "workflow":
        preflight = {"deny":"reject", "human_review":"hold_for_human",
                     "exact":"reconcile_exact_effect", "legacy":"legacy_runtime"}[proof.state]
        # Reconstruct from the original authenticated-fixture event, not from
        # an agent-supplied proof or a routed replacement. Fail on disagreement.
        if analyze(event) != proof:
            raise RuntimeError("WORKFLOW_PROOF_CHANGED")
    else:
        preflight = "runtime"
    result = runtime(event, proof)
    verdict = result["decision"]
    return {"decision": verdict, "reason": result["reason"], "mode": mode,
            "proof_state": proof.state, "proof_reason": proof.reason,
            "evidence_sha256": proof.evidence, "route": preflight,
            "execution_scope": "offline_synthetic_callback_only",
            "real_execution_authorized": False,
            "runtime_decision": verdict}


def check(wire, mode):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("INVALID_WIRE")
    return json.dumps(evaluate(json.loads(wire, object_pairs_hook=_unique), mode),
                      separators=(",", ":"), ensure_ascii=True)
