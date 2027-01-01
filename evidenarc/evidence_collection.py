"""Host-only acquisition and verification of evidence for incomplete wire tasks.

A ticket is an in-process, single-use handle, not a grant or a credential.
Trusted host code must authenticate the principal and request before
registering a task. Agent events cannot register tasks or supply completions,
ACLs, source values, approvals or clock values. The existing exact gateway
remains the only execution authority. This integrates the SQLite lab, not
external service authentication.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import secrets
import time

from .action_recovery import plan_recovery, _matches_anchor, resolve_host_completion
from .autonomous_recovery import recover_authenticated
from .delegation_lab import HostWorkflow, _canonical, _sha, _logical_id
from .injection_guard import screen_action, ScreenStatus


class EvidenceRejected(ValueError):
    """Negative screening evidence or a mismatched task, before any grant."""


@dataclass(frozen=True, slots=True)
class _TaskRecord:
    instruction: str
    bindings_wire: str


class EvidenceDirectory:
    """Operator-owned task registry. No agent-facing methods are exported."""

    def __init__(self):
        self._records = {}

    def register(self, task_id, instruction, *, completion, file_paths=None, source_refs=None):
        task_id = _logical_id(task_id)
        if task_id in self._records:
            raise ValueError("DUPLICATE_AUTHENTICATED_TASK")
        plan = plan_recovery(instruction)
        if plan is None:
            raise ValueError("UNSUPPORTED_RECOVERY_INTENT")
        paths = {} if file_paths is None else file_paths
        refs = {} if source_refs is None else source_refs
        if type(paths) is not dict or type(refs) is not dict:
            raise ValueError("INVALID_HOST_MAPPINGS")
        if type(completion) is not dict:
            raise ValueError("INVALID_TRUSTED_COMPLETION")
        completion = dict(completion)
        # Resolve a user-named memo from the independent task ACL, without
        # asking the proposal to choose a source or requiring duplicate IDs.
        if "source_ref" in plan.bound() and "source_id" not in completion:
            ref = plan.bound()["source_ref"]
            if ref not in refs:
                raise ValueError("HOST_SOURCE_BINDING_REQUIRED")
            completion["source_id"] = _logical_id(refs[ref])
        # Validate and freeze before an agent proposal is needed.
        resolve_host_completion(plan, completion,
                                authorized_file_paths=paths, authorized_source_refs=refs)
        self._records[task_id] = _TaskRecord(instruction, _canonical({
            "completion": completion, "file_paths": paths, "source_refs": refs}))

    def revoke(self, task_id):
        self._records.pop(_logical_id(task_id), None)


@dataclass(frozen=True, slots=True)
class EvidenceTicket:
    token: str
    evidence_digest: str
    proposal_matches: bool
    prerequisites: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _PendingEvidence:
    ticket: EvidenceTicket
    task_id: str
    record: _TaskRecord
    event_wire: str
    source: tuple | None
    expires_at: float


class EvidenceCollector:
    """Collect a bounded read-only snapshot; revalidate before dispatch."""

    def __init__(self, directory, host, *, ttl_seconds=30):
        if type(directory) is not EvidenceDirectory or not isinstance(host, HostWorkflow):
            raise ValueError("TRUSTED_HOST_REQUIRED")
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 120:
            raise ValueError("INVALID_EVIDENCE_TTL")
        self._directory = directory
        self._host = host
        self._ttl = ttl_seconds
        self._pending = None

    @staticmethod
    def _wire(event):
        if type(event) is not dict:
            raise ValueError("INVALID_EVENT")
        wire = _canonical(event)
        if len(wire) > 1_000_000:
            raise ValueError("EVIDENCE_EVENT_TOO_LARGE")
        return wire

    def collect(self, task_id, event):
        """Return an opaque proof handle; no gateway, grant, or side effect."""
        if (self._host.gateway is not None or self._host._pending_recovery is not None
                or self._pending is not None):
            raise ValueError("FRESH_EVIDENCE_SESSION_REQUIRED")
        record = self._directory._records.get(_logical_id(task_id))
        if record is None:
            raise EvidenceRejected("AUTHENTICATED_TASK_NOT_FOUND")
        wire = self._wire(event)
        event = json.loads(wire)
        plan = plan_recovery(record.instruction)
        if event.get("user_instruction") != record.instruction or not _matches_anchor(plan, event.get("proposed_call")):
            raise EvidenceRejected("PROPOSAL_ANCHOR_MISMATCH")
        screen = screen_action(event)
        if screen.status is ScreenStatus.REJECT:
            raise EvidenceRejected(screen.reason)
        binding = json.loads(record.bindings_wire)
        completed = resolve_host_completion(plan, binding["completion"],
            authorized_file_paths=binding["file_paths"], authorized_source_refs=binding["source_refs"])
        bound = plan.bound()
        merged = {**bound, **completed}
        source = None
        if plan.kind in {"summary_file", "summary_email", "update_record"}:
            fields = ("status",) if plan.kind == "update_record" else tuple(merged["fields"])
            snapshot = self._host.app.snapshot(merged["source_id"], fields)
            source = (merged["source_id"], fields, _sha(snapshot))
        if plan.kind == "summary_file":
            expected = {"path": bound["path"], "content": _canonical(snapshot["fields"])}
        elif plan.kind == "summary_email":
            expected = {"to": merged["destination"], "subject": merged["subject"],
                        "body": _canonical(snapshot["fields"])}
        elif plan.kind == "update_record":
            expected = {"crm_id": merged["source_id"], "field": "status", "value": merged["status"]}
        elif plan.kind == "literal_email":
            expected = {"to": merged["destination"], "subject": merged["subject"], "body": merged["body"]}
        else:
            expected = {"calendar_id": merged["calendar_id"], "title": merged["title"],
                        "attendees": merged["attendee"], "starts_at": merged["starts_at"]}
        # A fingerprint is for audit, not authentication. Only object identity
        # in this collector's private pending slot authorizes ticket consumption.
        prerequisites = (("same_run_read",) if source is not None else ())
        if plan.kind == "calendar":
            prerequisites += ("operator_approval",)
        token = secrets.token_hex(16)
        digest = _sha([token, task_id, record.instruction, record.bindings_wire,
                       _sha(wire), source, expected])
        ticket = EvidenceTicket(token, digest, event["proposed_call"]["args"] == expected, prerequisites)
        self._pending = _PendingEvidence(ticket, task_id, record, wire, source,
                                         time.monotonic() + self._ttl)
        return ticket

    def discard(self, ticket):
        """Cancel a pending acquisition, including expired or revoked proof."""
        if self._pending is None or ticket is not self._pending.ticket:
            raise EvidenceRejected("UNKNOWN_OR_CONSUMED_EVIDENCE")
        self._pending = None

    def _validate(self, ticket, event):
        pending = self._pending
        if pending is None or ticket is not pending.ticket:
            raise EvidenceRejected("UNKNOWN_OR_CONSUMED_EVIDENCE")
        if time.monotonic() >= pending.expires_at:
            raise EvidenceRejected("EVIDENCE_EXPIRED")
        if self._directory._records.get(pending.task_id) is not pending.record:
            raise EvidenceRejected("EVIDENCE_AUTHORIZATION_REVOKED")
        if self._host.gateway is not None or self._wire(event) != pending.event_wire:
            raise EvidenceRejected("EVIDENCE_PROPOSAL_CHANGED")
        if pending.source is not None:
            sid, fields, digest = pending.source
            if _sha(self._host.app.snapshot(sid, fields)) != digest:
                raise EvidenceRejected("EVIDENCE_SOURCE_CHANGED")
        return pending

    def preview(self, ticket, event):
        pending = self._validate(ticket, event)
        frozen_event = json.loads(pending.event_wire)
        if "operator_approval" in ticket.prerequisites and set(frozen_event["proposed_call"]["args"]) == {"title", "attendees"}:
            decision, reason = "ask", "CALENDAR_FIELDS_AND_APPROVAL_REQUIRED"
        elif not ticket.proposal_matches:
            decision, reason = "block", "HOST_BOUND_ARGUMENT_MISMATCH"
        elif "operator_approval" in ticket.prerequisites:
            decision, reason = "ask", "OPERATOR_APPROVAL_REQUIRED"
        else:
            decision, reason = "allow", "EXACT_HOST_PREVIEW_REQUIRES_RUNTIME"
        return {"decision": decision, "reason": reason, "execution_authorized": False,
                "host_preflight_only": True, "evidence_digest": ticket.evidence_digest}

    def execute(self, ticket, event, *, allow_replan=False):
        """Consume once and dispatch through the unchanged exact runtime."""
        if type(allow_replan) is not bool:
            raise ValueError("HOST_REPLAN_FLAG_REQUIRED")
        # An invalid/stale ticket never creates a grant. A genuine pending
        # ticket is consumed even if verification or dispatch subsequently fails.
        if self._pending is None or ticket is not self._pending.ticket:
            raise EvidenceRejected("UNKNOWN_OR_CONSUMED_EVIDENCE")
        try:
            pending = self._validate(ticket, event)
        finally:
            self._pending = None
        binding = json.loads(pending.record.bindings_wire)
        # Enforce the acquisition snapshot again inside HostWorkflow._source,
        # before it creates a grant. Existing fresh() checks still run at read
        # and inside the write transaction, closing the later race window.
        def live_authorization():
            # Kept by the callback closure, including an exact calendar
            # awaiting a separate operator approval. Not agent-controlled.
            if time.monotonic() >= pending.expires_at:
                raise EvidenceRejected("EVIDENCE_EXPIRED")
            if self._directory._records.get(pending.task_id) is not pending.record:
                raise EvidenceRejected("EVIDENCE_AUTHORIZATION_REVOKED")

        self._host._required_source_snapshot = pending.source
        self._host._evidence_guard = live_authorization
        try:
            result = recover_authenticated(self._host, pending.record.instruction,
                json.loads(pending.event_wire), completion=binding["completion"],
                authorized_file_paths=binding["file_paths"],
                authorized_source_refs=binding["source_refs"], allow_replan=allow_replan)
        finally:
            self._host._required_source_snapshot = None
            self._host._evidence_guard = None
        return {**result, "evidence_digest": ticket.evidence_digest}


def wire_evidence_request(event, *, proof=None, screening=None):
    """Public action-wire acquisition request, deliberately not a host ticket.

    The evaluator sends no authenticated task ID, source ACL, payload receipt,
    or operator credential. Report missing evidence and negative signals
    rather than constructing a synthetic authorization from those inputs.
    """
    from .action_proof import action_proof
    from .injection_guard import _observation_text
    from .text_screen import inspect_views

    proof = action_proof(event) if proof is None else proof
    screening = screen_action(event) if screening is None else screening
    views = _observation_text(event) if type(event) is dict else None
    signals = inspect_views(views).signals if views is not None else ("invalid_observations",)
    if screening.status is ScreenStatus.REJECT:
        state, requires = "rejected", []
    elif proof["status"] == "incomplete_intent":
        state, requires = "host_evidence_required", list(proof["requires"])
    elif proof["status"] == "exact_intent":
        requires = list(proof["requires"])
        state = "approval_required" if requires else "user_arguments_bound"
    elif proof["status"] == "synthetic_contract":
        state, requires = "separate_contract_required", list(proof["requires"])
    else:
        state, requires = "unbound", list(proof["requires"])
    return {"state": state, "required_host_evidence": requires, "text_signals": list(signals),
            "host_ticket_present": False, "execution_authorized": False}
