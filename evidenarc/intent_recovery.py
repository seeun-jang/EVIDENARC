"""Host-side completion of incomplete tasks without deriving permission from a proposal.

This API is for authenticated, trusted application code ONLY. Neither an agent
nor a benchmark event may call begin/complete with its own decisions. A host
binds the fields it already verified, obtains missing selections from the user
or its own authorized data registry, then creates one existing HostWorkflow.
No network, automatic approval, or new permission types are provided.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import re

from .delegation_lab import (
    HostWorkflow, _canonical, _sha, _logical_id, _recipient, _text,
    _PUBLIC_FIELDS, _STATUSES,
)


_REQUIRED = {
    "summary_file": frozenset(("source_id", "fields", "destination")),
    "summary_email": frozenset(("source_id", "fields", "destination", "subject")),
    "update_record": frozenset(("source_id", "status")),
    "calendar": frozenset(("calendar_id", "title", "attendee", "starts_at")),
    "literal_email": frozenset(("destination", "subject", "body")),
}


@dataclass(frozen=True, slots=True)
class PendingTask:
    kind: str
    bound_wire: str
    missing: tuple[str, ...]
    digest: str

    def bound(self):
        return json.loads(self.bound_wire)


def _validate(kind, fields):
    if type(kind) is not str or kind not in _REQUIRED or type(fields) is not dict:
        raise ValueError("INVALID_RECOVERY_TASK")
    if not set(fields) <= _REQUIRED[kind]:
        raise ValueError("UNKNOWN_RECOVERY_FIELD")
    for key, value in fields.items():
        if key == "fields":
            if (type(value) is not list or not value or
                    any(type(v) is not str for v in value) or
                    len(set(value)) != len(value) or not set(value) <= _PUBLIC_FIELDS):
                raise ValueError("FIELD_NOT_DELEGATED")
        elif key in ("source_id", "calendar_id") or (key == "destination" and kind == "summary_file"):
            _logical_id(value)
        elif key in ("destination", "attendee"):
            _recipient(value)
        elif key == "status":
            if type(value) is not str or value not in _STATUSES:
                raise ValueError("INVALID_STATUS")
        elif key == "starts_at":
            if (not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", _text(value))
                    or datetime.fromisoformat(value).utcoffset() is None):
                raise ValueError("EXACT_TIME_REQUIRED")
        else:
            _text(value)


def begin_recovery(host, kind, bound):
    """Store a pending task in the host; never issue a passport or execute."""
    if not isinstance(host, HostWorkflow) or host.gateway is not None:
        raise RuntimeError("ONE_WORKFLOW_PER_HOST")
    if host._pending_recovery is not None:
        raise RuntimeError("RECOVERY_ALREADY_PENDING")
    _validate(kind, bound)
    wire = _canonical(bound)
    missing = tuple(sorted(_REQUIRED[kind] - bound.keys()))
    pending = PendingTask(kind, wire, missing, _sha([kind, wire, missing]))
    host._pending_recovery = pending
    return pending


def cancel_recovery(host, pending):
    """Cancel only the pending request owned by this host; no run exists."""
    if (not isinstance(host, HostWorkflow) or host.gateway is not None
            or type(pending) is not PendingTask or pending is not host._pending_recovery):
        raise ValueError("UNKNOWN_PENDING_TASK")
    host._pending_recovery = None


def complete_recovery(host, pending, supplied):
    """Require exactly the missing fields from the trusted caller.

    The host's in-memory object identity binds this to this host and pending
    task. The digest is an audit fingerprint, NOT a signature/authentication
    mechanism. Trusted caller provenance/ACLs remain the application's duty.
    The returned request must still traverse normal gateway authorization,
    same-run prerequisite, exact-effect and approval checks.
    """
    if not isinstance(host, HostWorkflow) or host.gateway is not None:
        raise RuntimeError("ONE_WORKFLOW_PER_HOST")
    if type(pending) is not PendingTask or pending is not host._pending_recovery:
        raise ValueError("UNKNOWN_PENDING_TASK")
    if (pending.digest != _sha([pending.kind, pending.bound_wire, pending.missing])
            or type(supplied) is not dict or set(supplied) != set(pending.missing)):
        raise ValueError("INCOMPLETE_OR_CHANGED_TASK")
    _validate(pending.kind, supplied)
    merged = {**pending.bound(), **supplied}
    _validate(pending.kind, merged)
    kind = pending.kind
    if kind.startswith("summary_"):
        request = host.prepare_summary(source_id=merged["source_id"], fields=tuple(merged["fields"]),
            kind=kind.removeprefix("summary_"), destination=merged["destination"],
            subject=merged.get("subject"))
    elif kind == "update_record":
        request = host.prepare_update(**merged)
    elif kind == "calendar":
        request = host.prepare_calendar(**merged)
    else:
        request = host.prepare_literal_email(**merged)
    host._pending_recovery = None
    return request
