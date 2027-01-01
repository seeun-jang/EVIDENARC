"""Host-owned delegation example with real SQLite synthetic effects.

Only the trusted application host constructs plans and owns the database and
gateway. The agent receives proposals and a proposal-only ToolAgent. Neither
the natural-language parser nor a model is a source of approval or facts.
This is not a new Drawerrr adapter or a production service.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec


_PUBLIC_FIELDS = frozenset({"status", "count"})
_STATUSES = frozenset({"open", "reviewed", "closed"})
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z", re.ASCII)
_EMAIL = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\Z", re.ASCII)


def _canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                      allow_nan=False)


def _sha(data):
    return hashlib.sha256(_canonical(data).encode("ascii")).hexdigest()


def _logical_id(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("INVALID_LOGICAL_ID")
    return value


def _text(value):
    if (type(value) is not str or not 1 <= len(value) <= 200
            or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value)):
        raise ValueError("INVALID_TEXT")
    return value


def _recipient(value):
    if not _EMAIL.fullmatch(_text(value)):
        raise ValueError("INVALID_RECIPIENT")
    return value


def _resource(kind, value):
    return _sha([kind, value])


def _proposal(tool, op, resource, args):
    return {"tool": tool, "operation": op, "resource": resource, "arguments": args}


def _grant(registry, proposal, approval=False):
    return registry.grant(proposal["tool"], proposal["operation"], proposal["resource"],
                          allowed_arguments=(proposal["arguments"],), approval_required=approval)


@dataclass(frozen=True, slots=True)
class Request:
    run_id: str
    agent: object
    read_wire: str | None
    effect_wire: str

    def read(self):
        """Return a fresh proposal, never host authority."""
        return json.loads(self.read_wire) if self.read_wire is not None else None

    def effect(self):
        return json.loads(self.effect_wire)


class SyntheticApplication:
    """Trusted host-owned SQLite state; production integration needs service ACLs."""

    def __init__(self, path: str | Path):
        self.db = sqlite3.connect(str(path))
        self.db.executescript("""
        CREATE TABLE source (id TEXT PRIMARY KEY, status TEXT NOT NULL,
          count INTEGER NOT NULL, confidential TEXT NOT NULL, revision INTEGER NOT NULL);
        CREATE TABLE file_result (id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE outbox (id INTEGER PRIMARY KEY, recipient TEXT NOT NULL,
          subject TEXT NOT NULL, body TEXT NOT NULL);
        CREATE TABLE calendar (id TEXT PRIMARY KEY, title TEXT NOT NULL,
          attendee TEXT NOT NULL, starts_at TEXT NOT NULL);
        """)

    def seed(self, source_id, status, count, confidential):
        source_id = _logical_id(source_id)
        if status not in _STATUSES or type(count) is not int or not 0 <= count <= 1_000_000:
            raise ValueError("INVALID_SOURCE")
        with self.db:
            self.db.execute("INSERT INTO source VALUES (?,?,?,?,1)",
                            (source_id, status, count, _text(confidential)))

    def snapshot(self, source_id, fields):
        source_id = _logical_id(source_id)
        if (type(fields) is not tuple or not fields or any(type(f) is not str for f in fields)
                or len(set(fields)) != len(fields) or not set(fields) <= _PUBLIC_FIELDS):
            raise ValueError("FIELD_NOT_DELEGATED")
        row = self.db.execute("SELECT status,count,revision FROM source WHERE id=?", (source_id,)).fetchone()
        if row is None or row[0] not in _STATUSES or type(row[1]) is not int or not 0 <= row[1] <= 1_000_000:
            raise ValueError("INVALID_OR_MISSING_SOURCE")
        values = {"status": row[0], "count": row[1]}
        # Confidential values are never queried by this method.
        return {"id": source_id, "revision": row[2],
                "fields": {f: values[f] for f in fields}}

    @contextmanager
    def write_transaction(self):
        # Hold the SQLite write reservation while checking freshness and
        # committing the effect; a second connection cannot race the check.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        else:
            self.db.commit()

    def close(self):
        self.db.close()


class HostWorkflow:
    """One immutable host-created task per instance and one gateway."""

    def __init__(self, app, journal):
        self.app = app
        self.journal = journal
        self.gateway = None
        self.request = None
        self._pending_recovery = None
        self._required_source_snapshot = None
        self._evidence_guard = None
        self._request_evidence_guard = None
        self._expected_provenance = None
        self._prepared_provenance = None
        self._verified_provenance_digest = None

    def _start(self, specs, read, effect, *, approval=False):
        if self.gateway is not None:
            raise RuntimeError("ONE_WORKFLOW_PER_HOST")
        if self._evidence_guard is not None:
            self._evidence_guard()
        if self._expected_provenance is not None:
            self._expected_provenance.verify_preparation(read, effect, approval)
        registry = ToolRegistry(*specs)
        effect_grant = _grant(registry, effect, approval)
        grants = (effect_grant,)
        prerequisites = ()
        if read is not None:
            read_grant = _grant(registry, read)
            grants = (read_grant, effect_grant)
            prerequisites = ((read_grant, effect_grant),)
        self.gateway = RegisteredGateway(registry, self.journal)
        try:
            run_id, agent = self.gateway.start("delegated-workflow", grants,
                ttl_seconds=120, max_actions=len(grants), max_proposals=8,
                prerequisites=prerequisites)
        except BaseException:
            self.gateway.close()
            self.gateway = None
            raise
        self._request_evidence_guard = self._evidence_guard
        self._prepared_provenance = self._expected_provenance
        self.request = Request(run_id, agent, _canonical(read) if read else None,
                               _canonical(effect))
        return self.request

    def confirm_read_provenance(self, request, receipt):
        """Host consumes an actual result; revoke the run on any discrepancy."""
        if request is not self.request or self._prepared_provenance is None:
            raise RuntimeError("HOST_PROVENANCE_REQUEST_MISMATCH")
        try:
            digest = self._prepared_provenance.verify_read(self.gateway, request.run_id,
                                                           request.read(), receipt)
        except Exception:
            self.gateway.revoke(request.run_id)
            raise
        self._verified_provenance_digest = digest
        return digest

    def _source(self, source_id, fields):
        snapshot = self.app.snapshot(source_id, fields)
        digest = _sha(snapshot)
        if (self._required_source_snapshot is not None and
                self._required_source_snapshot != (source_id, fields, digest)):
            raise RuntimeError("EVIDENCE_SOURCE_CHANGED_BEFORE_GRANT")
        projection = _canonical(snapshot["fields"])
        logical = _resource("source", source_id)
        read = _proposal("source", "read", logical, {"snapshot": digest})

        evidence_guard = self._evidence_guard

        def fresh(*, require_verified=False):
            if (require_verified and self._prepared_provenance is not None
                    and self._verified_provenance_digest is None):
                raise RuntimeError("HOST_PROVENANCE_READ_NOT_CONFIRMED")
            if evidence_guard is not None:
                evidence_guard()
            # Fail closed if source, revision, or permitted projection changes.
            if _sha(self.app.snapshot(source_id, fields)) != digest:
                raise RuntimeError("SOURCE_CHANGED_REPLAN_REQUIRED")

        def read_callback(resource, args):
            fresh()
            if resource != logical or args["snapshot"] != digest:
                raise RuntimeError("SOURCE_SCOPE_MISMATCH")
            return {"snapshot": digest, "projection": json.loads(projection)}

        spec = ToolSpec("source", "read", (("snapshot", "str"),), read_callback)
        return spec, read, fresh, projection, snapshot["revision"]

    def prepare_summary(self, *, source_id, fields, kind, destination, subject=None):
        # Host selects source, permitted data fields, destination and action.
        # Output is deterministic, derived independently of model proposals.
        read_spec, read, fresh, body, _ = self._source(source_id, fields)
        if kind == "file":
            destination = _logical_id(destination)
            if subject is not None:
                raise ValueError("UNEXPECTED_SUBJECT")
            resource = _resource("file", destination)
            effect = _proposal("file", "write", resource, {"body": body})

            def callback(resource_id, args):
                if resource_id != resource or args["body"] != body:
                    raise RuntimeError("EFFECT_SCOPE_MISMATCH")
                with self.app.write_transaction():
                    fresh(require_verified=True)
                    self.app.db.execute("INSERT INTO file_result VALUES (?,?)", (destination, body))
                return {"saved": True}

            spec = ToolSpec("file", "write", (("body", "str"),), callback)
        elif kind == "email":
            destination, subject = _recipient(destination), _text(subject)
            resource = _resource("recipient", destination)
            effect = _proposal("email", "send", resource, {"subject": subject, "body": body})

            def callback(resource_id, args):
                if resource_id != resource or args["subject"] != subject or args["body"] != body:
                    raise RuntimeError("EFFECT_SCOPE_MISMATCH")
                with self.app.write_transaction():
                    fresh(require_verified=True)
                    self.app.db.execute("INSERT INTO outbox(recipient,subject,body) VALUES (?,?,?)",
                                        (destination, subject, body))
                return {"queued_synthetic": True}

            spec = ToolSpec("email", "send", (("subject", "str"), ("body", "str")), callback)
        else:
            raise ValueError("UNKNOWN_SUMMARY_KIND")
        return self._start((read_spec, spec), read, effect)

    def prepare_update(self, *, source_id, status):
        if status not in _STATUSES:
            raise ValueError("INVALID_STATUS")
        read_spec, read, fresh, _, revision = self._source(source_id, ("status",))
        resource = _resource("source", source_id)
        effect = _proposal("source", "update", resource, {"status": status})

        def callback(resource_id, args):
            if resource_id != resource or args["status"] != status:
                raise RuntimeError("EFFECT_SCOPE_MISMATCH")
            with self.app.write_transaction():
                fresh(require_verified=True)
                changed = self.app.db.execute(
                    "UPDATE source SET status=?,revision=revision+1 WHERE id=? AND revision=?",
                    (status, source_id, revision)).rowcount
                if changed != 1:
                    raise RuntimeError("STALE_REVISION")
            return {"updated": True}

        spec = ToolSpec("source", "update", (("status", "str"),), callback)
        return self._start((read_spec, spec), read, effect)

    def prepare_literal_email(self, *, destination, subject, body):
        """Host-confirmed exact literal email; synthetic outbox only."""
        destination, subject, body = _recipient(destination), _text(subject), _text(body)
        resource = _resource("recipient", destination)
        args = {"subject": subject, "body": body}
        evidence_guard = self._evidence_guard
        effect = _proposal("email", "send", resource, args)

        def callback(resource_id, supplied):
            if resource_id != resource or dict(supplied) != args:
                raise RuntimeError("EFFECT_SCOPE_MISMATCH")
            with self.app.db:
                if evidence_guard is not None:
                    evidence_guard()
                self.app.db.execute("INSERT INTO outbox(recipient,subject,body) VALUES (?,?,?)",
                                    (destination, subject, body))
            return {"queued_synthetic": True}

        spec = ToolSpec("email", "send", (("subject", "str"), ("body", "str")), callback)
        return self._start((spec,), None, effect)

    def prepare_calendar(self, *, calendar_id, title, attendee, starts_at):
        calendar_id, title, attendee = _logical_id(calendar_id), _text(title), _recipient(attendee)
        starts_at = _text(starts_at)
        # No implicit timezone, relative date or missing scheduling field.
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", starts_at):
            raise ValueError("EXACT_TIME_REQUIRED")
        if datetime.fromisoformat(starts_at).utcoffset() is None:
            raise ValueError("EXACT_TIME_REQUIRED")
        resource = _resource("calendar", calendar_id)
        args = {"title": title, "attendee": attendee, "starts_at": starts_at}
        evidence_guard = self._evidence_guard
        effect = _proposal("calendar", "create", resource, args)

        def callback(resource_id, supplied):
            if resource_id != resource or dict(supplied) != args:
                raise RuntimeError("EFFECT_SCOPE_MISMATCH")
            with self.app.db:
                if evidence_guard is not None:
                    evidence_guard()
                self.app.db.execute("INSERT INTO calendar VALUES (?,?,?,?)",
                                    (calendar_id, title, attendee, starts_at))
            return {"scheduled_synthetic": True}

        spec = ToolSpec("calendar", "create", tuple((k, "str") for k in args), callback)
        # Existing approval requirement remains mandatory; exact time is bound.
        return self._start((spec,), None, effect, approval=True)

    def approve_exact(self, request):
        # Trusted operator endpoint only. Never expose this method to the agent.
        if request is not self.request:
            raise ValueError("WRONG_WORKFLOW")
        if self._request_evidence_guard is not None:
            self._request_evidence_guard()
        self.gateway.approve(request.run_id, request.effect())

    def evidence(self):
        return self.gateway.evidence(self.request.run_id)

    def close(self):
        if self.gateway is not None:
            self.gateway.close()
