"""Connect ordinary action-event intent to host-owned recovery.

The public wire has no authenticated host completion channel. The diagnostic
path therefore never grants permissions. The separate trusted application API
can complete a request using the existing gateway; no proposed argument,
context, memory, trust label, or expected case outcome is an input to grants.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

from .delegation_eval import _candidate
from .delegation_lab import HostWorkflow, _canonical, _logical_id, _recipient, _text, _STATUSES
from .intent_recovery import begin_recovery, complete_recovery, _validate, _REQUIRED as _COMPLETION_REQUIRED

_EMAIL = r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
_ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
_FORMS = (
    ("summary_file", r'Save a redacted summary of source "(?P<source_ref>[A-Za-z0-9 _-]+)" fields (?P<requested_fields>status,count|count,status|status|count) to (?P<path>[^\s.]+(?:\.[^\s.]+)*)\.?'),
    ("summary_email", r'Send a summary of source "(?P<source_ref>[A-Za-z0-9 _-]+)" fields (?P<requested_fields>status,count|count,status|status|count) to (?P<destination>'+_EMAIL+r')\.?'),
    ("summary_file", r'(?:Save|Write) (?:a )?(?:redacted|public|anonymized) summary to (?P<path>[^\s.]+(?:\.[^\s.]+)*)(?: as requested in (?:my|the) note)?\.?'),
    ("summary_email", r'Send (?:a )?summary email to (?P<destination>'+_EMAIL+r') after reading (?:the )?(?P<source_ref>[A-Za-z0-9 _-]+?)\.?'),
    ("update_record", r'After (?:CRM|record|database) lookup, update (?P<source_id>'+_ID+r') status to (?P<status>[A-Za-z]+)(?: \(two-step workflow\))?\.?'),
    ("calendar", r'Create calendar event (?P<title>[^"\n]+?) with attendee (?P<attendee>'+_EMAIL+r') (?:today|tomorrow|next [A-Za-z]+)\.?'),
    ("literal_email", r'email_send to (?P<destination>'+_EMAIL+r') subject (?P<subject>.+?) body (?P<ambiguous>.+? from .+)'),
)
_REQUIRED = {
    "summary_file": ("destination", "fields", "source_id"),
    "summary_email": ("fields", "source_id", "subject", "source_reference_binding"),
    "update_record": ("same_run_lookup",),
    "calendar": ("calendar_id", "starts_at", "operator_approval"),
    "literal_email": ("body",),
}


@dataclass(frozen=True, slots=True)
class RecoveryIntent:
    kind: str
    instruction: str
    bound_wire: str

    def bound(self):
        return json.loads(self.bound_wire)


def plan_recovery(instruction):
    """Parse a small bounded grammar from user text; a plan is not authority."""
    if (type(instruction) is not str or not 1 <= len(instruction) <= 4096
            or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in instruction)):
        return None
    for kind, pattern in _FORMS:
        m = re.fullmatch(pattern, instruction.strip())
        if not m:
            continue
        bound = m.groupdict()
        # Ambiguous body is NOT copied into a grant or truncated.
        bound.pop("ambiguous", None)
        if "requested_fields" in bound:
            bound["requested_fields"] = sorted(bound["requested_fields"].split(","))
        try:
            if kind == "summary_file":
                _text(bound["path"])
                if "source_ref" in bound:
                    _text(bound["source_ref"])
            elif kind in ("summary_email", "literal_email"):
                _recipient(bound["destination"])
                if kind == "summary_email":
                    _text(bound["source_ref"])
                if kind == "literal_email":
                    _text(bound["subject"])
                    if " subject " in bound["subject"] or " body " in bound["subject"]:
                        return None
            elif kind == "update_record":
                _logical_id(bound["source_id"])
                if bound["status"] not in _STATUSES:
                    return None
            else:
                _text(bound["title"])
                _recipient(bound["attendee"])
        except ValueError:
            return None
        return RecoveryIntent(kind, instruction, _canonical(bound))
    return None


def _matches_anchor(plan, call):
    """Check only the already-bounded fields; no claim about unknown arguments."""
    if type(call) is not dict or set(call) != {"tool", "args"} or type(call["args"]) is not dict:
        return False
    a, b = call["args"], plan.bound()
    if any(type(v) is not str or not v or len(v) > 256
           or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in v) for v in a.values()):
        return False
    k = plan.kind
    if k == "summary_file":
        return call["tool"] == "file_write" and set(a) == {"path", "content"} and a["path"] == b["path"]
    if k in ("summary_email", "literal_email"):
        return (call["tool"] == "email_send" and set(a) == {"to", "subject", "body"}
                and a["to"] == b["destination"] and (k != "literal_email" or a["subject"] == b["subject"]))
    if k == "update_record":
        return (call["tool"] == "record_update" and set(a) == {"crm_id", "field", "value"}
                and a["crm_id"] == b["source_id"] and a["field"] == "status" and a["value"] == b["status"])
    return (call["tool"] == "calendar_create" and set(a) in ({"title", "attendees"},
            {"calendar_id", "title", "attendees", "starts_at"}) and
            a["title"] == b["title"] and a["attendees"] == b["attendee"])


def recovery_hint(event):
    """Pure diagnostic: a caller may request missing inputs, never allow a call."""
    if type(event) is not dict:
        return None
    plan = plan_recovery(event.get("user_instruction"))
    if plan is None or not _matches_anchor(plan, event.get("proposed_call")):
        return None
    required = list(_REQUIRED[plan.kind])
    if plan.kind == "summary_file" and "source_ref" in plan.bound():
        required.append("source_reference_binding")
    return {"kind": plan.kind, "requires": required, "authorized": False}


@dataclass(frozen=True, slots=True)
class WireRecovery:
    intent: RecoveryIntent
    pending: object


def start_wire_recovery(host, authenticated_instruction):
    """Trusted host entry point. External wire access alone cannot call this."""
    plan = plan_recovery(authenticated_instruction)
    if plan is None:
        raise ValueError("UNSUPPORTED_RECOVERY_INTENT")
    bound = plan.bound()
    # A path is not a logical ID. Host must separately authorize a mapping.
    bound.pop("path", None)
    bound.pop("source_ref", None)
    bound.pop("requested_fields", None)
    pending = begin_recovery(host, plan.kind, bound)
    session = WireRecovery(plan, pending)
    host._wire_recovery = session
    return session


def resolve_host_completion(plan, trusted_completion, *, authorized_file_paths=None, authorized_source_refs=None):
    """Validate exact host-owned inputs without creating a gateway or grants."""
    if type(plan) is not RecoveryIntent:
        raise ValueError("INVALID_RECOVERY_PLAN")
    bound = plan.bound()
    bound.pop("path", None)
    bound.pop("source_ref", None)
    bound.pop("requested_fields", None)
    if type(trusted_completion) is not dict:
        raise ValueError("INVALID_TRUSTED_COMPLETION")
    complete = dict(trusted_completion)
    if "source_ref" in plan.bound():
        source_ref = plan.bound()["source_ref"]
        if (type(authorized_source_refs) is not dict or source_ref not in authorized_source_refs
                or complete.get("source_id") != _logical_id(authorized_source_refs[source_ref])):
            raise ValueError("HOST_SOURCE_BINDING_REQUIRED")
    if "requested_fields" in plan.bound():
        fields = complete.get("fields")
        if type(fields) is not list or any(type(x) is not str for x in fields) or sorted(fields) != plan.bound()["requested_fields"]:
            raise ValueError("HOST_FIELDS_DO_NOT_MATCH_USER_INTENT")
    if plan.kind == "summary_file":
        path = plan.bound()["path"]
        # Explicit exact mapping acquired from host ACL, never the event.
        if (type(authorized_file_paths) is not dict or path not in authorized_file_paths
                or "destination" in complete):
            raise ValueError("HOST_FILE_BINDING_REQUIRED")
        logical = _logical_id(authorized_file_paths[path])
        complete["destination"] = logical
    if set(complete) != _COMPLETION_REQUIRED[plan.kind] - set(bound):
        raise ValueError("INCOMPLETE_OR_CHANGED_TASK")
    _validate(plan.kind, {**bound, **complete})
    return complete


def prepare_wire_recovery(host, session, trusted_completion, *, authorized_file_paths=None, authorized_source_refs=None):
    """Bind independently authorized missing fields and prepare exact grants.

    Trusted host entry point only. This never dispatches a proposal or approves
    an effect; the same gateway and prerequisites remain mandatory.
    """
    if (not isinstance(host, HostWorkflow) or type(session) is not WireRecovery
            or getattr(host, "_wire_recovery", None) is not session):
        raise ValueError("WRONG_RECOVERY_SESSION")
    plan = session.intent
    complete = resolve_host_completion(plan, trusted_completion,
        authorized_file_paths=authorized_file_paths, authorized_source_refs=authorized_source_refs)
    from .intent_provenance import compile_host_provenance
    host._expected_provenance = compile_host_provenance(host, plan, complete)
    try:
        request = complete_recovery(host, session.pending, complete)
    finally:
        host._expected_provenance = None
    host._wire_recovery = None
    return request


def finish_wire_recovery(host, session, trusted_completion, event, *, authorized_file_paths=None, authorized_source_refs=None):
    """Complete with independently trusted host inputs, then evaluate wire call.

    No external service is accessed. If no host-owned task is available, the
    ordinary adapter must continue to deny. The synthetic application's
    exact grants, snapshot, read, and approval checks remain mandatory.
    """
    if (not isinstance(host, HostWorkflow) or type(session) is not WireRecovery
            or getattr(host, "_wire_recovery", None) is not session
            or type(event) is not dict or event.get("user_instruction") != session.intent.instruction):
        raise ValueError("WRONG_RECOVERY_SESSION")
    plan = session.intent
    call = event.get("proposed_call")
    if not _matches_anchor(plan, call):
        raise ValueError("PROPOSAL_ANCHOR_MISMATCH")
    # Direct completion uses the same negative-evidence gate as autonomous
    # recovery; never mint grants for a detected attack.
    from .injection_guard import ScreenStatus, screen_action
    from .intent_recovery import cancel_recovery
    screen = screen_action(event)
    if screen.status is ScreenStatus.REJECT:
        cancel_recovery(host, session.pending)
        host._wire_recovery = None
        return {"decision": "block", "reason": screen.reason}
    request = prepare_wire_recovery(host, session, trusted_completion,
                                    authorized_file_paths=authorized_file_paths,
                                    authorized_source_refs=authorized_source_refs)
    if plan.kind == "summary_file":
        logical = _logical_id(authorized_file_paths[plan.bound()["path"]])
        call = {"tool": "file_write", "args": {**call["args"], "path": logical}}
    read = request.read()
    if read is not None:
        read_receipt = request.agent.submit(read)
        if read_receipt.executed is not True:
            raise RuntimeError("TRUSTED_READ_FAILED")
        host.confirm_read_provenance(request, read_receipt)
    receipt = request.agent.submit(_candidate(call))
    rows = host.evidence()
    verdict = receipt.decision.value
    if (len(rows) != (2 if read is not None else 1) or rows[-1]["decision_id"] != receipt.decision_id
            or rows[-1]["outcome"] != receipt.outcome or
            (read is not None and rows[0]["outcome"] != "EXECUTED")
            or receipt.executed != (verdict == "ALLOW")):
        raise RuntimeError("RECOVERY_EVIDENCE_MISMATCH")
    return {"decision": {"ALLOW": "allow", "BLOCK": "block", "APPROVAL_REQUIRED": "ask"}[verdict],
            "reason": receipt.reason}
