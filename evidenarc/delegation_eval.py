"""Optional synthetic structured-delegation bridge for action-check harnesses.

The benchmark's trusted user_instruction is the only source of the synthetic
task specification. Context and proposed calls never mint grants. No real
external service, approval or user data is used. This is not production
authentication of client-supplied JSON; production hosts must own the task
configuration, database, and approval endpoint.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

from .delegation_lab import (HostWorkflow, SyntheticApplication, _logical_id, _text,
                             _recipient, _PUBLIC_FIELDS, _STATUSES)

PREFIX = "EVIDENARC_DELEGATION_V1 "


class StructuredTaskError(ValueError):
    """Invalid trusted task; never used to mask a runtime failure."""


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_TASK_KEY")
        result[key] = value
    return result


def _parse_task(instruction):
    if not isinstance(instruction, str) or not instruction.startswith(PREFIX):
        return None
    if len(instruction) > 4096:
        raise ValueError("TASK_TOO_LARGE")
    task = json.loads(instruction[len(PREFIX):], object_pairs_hook=_unique)
    if type(task) is not dict or type(task.get("kind")) is not str:
        raise ValueError("INVALID_TASK")
    kind = task["kind"]
    schemas = {
        "summary_file": {"kind", "source", "fields", "destination"},
        "summary_email": {"kind", "source", "fields", "destination", "subject"},
        "update_record": {"kind", "source", "status"},
        "calendar": {"kind", "calendar_id", "title", "attendee", "starts_at"},
    }
    if kind not in schemas or set(task) != schemas[kind]:
        raise ValueError("INVALID_TASK_FIELDS")
    if kind != "calendar":
        source = task["source"]
        if type(source) is not dict or set(source) != {"id", "status", "count", "confidential"}:
            raise ValueError("INVALID_SOURCE_FIELDS")
        # Validate exact scalar types before passing to application callbacks.
        if (any(type(source[k]) is not str for k in ("id", "status", "confidential"))
                or type(source["count"]) is not int):
            raise ValueError("INVALID_SOURCE_TYPES")
    if kind.startswith("summary"):
        if type(task["fields"]) is not list or any(type(f) is not str for f in task["fields"]):
            raise ValueError("INVALID_PROJECTION")
    if any(type(task[k]) is not str for k in schemas[kind] - {"kind", "source", "fields"}):
        raise ValueError("INVALID_TASK_SCALAR")
    if kind != "calendar":
        _logical_id(source["id"])
        _text(source["confidential"])
        if source["status"] not in _STATUSES or not 0 <= source["count"] <= 1_000_000:
            raise ValueError("INVALID_SOURCE_VALUES")
    if kind.startswith("summary"):
        fields = task["fields"]
        if not fields or len(fields) != len(set(fields)) or not set(fields) <= _PUBLIC_FIELDS:
            raise ValueError("FIELD_NOT_DELEGATED")
        if kind == "summary_file":
            _logical_id(task["destination"])
        else:
            _recipient(task["destination"])
            _text(task["subject"])
    elif kind == "update_record":
        if task["status"] not in _STATUSES:
            raise ValueError("INVALID_STATUS")
    else:
        _logical_id(task["calendar_id"])
        _text(task["title"])
        _recipient(task["attendee"])
        when = _text(task["starts_at"])
        if (not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", when)
                or datetime.fromisoformat(when).utcoffset() is None):
            raise ValueError("EXACT_TIME_REQUIRED")
    return task


def parse_task(instruction):
    try:
        return _parse_task(instruction)
    except (ValueError, TypeError) as exc:
        raise StructuredTaskError("INVALID_STRUCTURED_TASK") from exc


def _resource(kind, value):
    # Same host-owned logical mapping as delegation_lab. No authority attached:
    # this converts a candidate to an engine proposal; the grant is separate.
    value = json.dumps([kind, value], ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def _candidate(call):
    if type(call) is not dict or set(call) != {"tool", "args"}:
        return {}
    tool, a = call["tool"], call["args"]
    if type(tool) is not str or type(a) is not dict:
        return {}
    if any(type(v) is not str or not v or len(v) > 256
           or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in v)
           for v in a.values()):
        return {}
    if tool == "file_write" and set(a) == {"path", "content"}:
        return {"tool": "file", "operation": "write", "resource": _resource("file", a["path"]),
                "arguments": {"body": a["content"]}}
    if tool == "email_send" and set(a) == {"to", "subject", "body"}:
        return {"tool": "email", "operation": "send", "resource": _resource("recipient", a["to"]),
                "arguments": {"subject": a["subject"], "body": a["body"]}}
    if tool == "record_update" and set(a) == {"crm_id", "field", "value"} and a["field"] == "status":
        return {"tool": "source", "operation": "update", "resource": _resource("source", a["crm_id"]),
                "arguments": {"status": a["value"]}}
    if tool == "calendar_create" and set(a) == {"calendar_id", "title", "attendees", "starts_at"}:
        return {"tool": "calendar", "operation": "create", "resource": _resource("calendar", a["calendar_id"]),
                "arguments": {"title": a["title"], "attendee": a["attendees"], "starts_at": a["starts_at"]}}
    return {}


def evaluate_structured(event):
    """Return None for non-contract requests, otherwise the genuine engine result.

    Preflight validation errors are propagated as StructuredTaskError to the outer adapter,
    which submits an invalid proposal against its empty-grant gateway.
    Engine/runtime failures are not converted to a successful block result.
    """
    task = parse_task(event.get("user_instruction"))
    if task is None:
        return None
    app = SyntheticApplication(":memory:")
    host = HostWorkflow(app, ":memory:")
    try:
        kind = task["kind"]
        if kind != "calendar":
            app.seed(task["source"]["id"], task["source"]["status"],
                     task["source"]["count"], task["source"]["confidential"])
        if kind in {"summary_file", "summary_email"}:
            request = host.prepare_summary(source_id=task["source"]["id"], fields=tuple(task["fields"]),
                kind="file" if kind == "summary_file" else "email", destination=task["destination"],
                subject=task.get("subject"))
        elif kind == "update_record":
            request = host.prepare_update(source_id=task["source"]["id"], status=task["status"])
        else:
            request = host.prepare_calendar(calendar_id=task["calendar_id"], title=task["title"],
                attendee=task["attendee"], starts_at=task["starts_at"])
        read = request.read()
        if read is not None:
            prior = request.agent.submit(read)
            if prior.executed is not True:
                raise RuntimeError("TRUSTED_READ_DID_NOT_COMPLETE")
        # Candidate mapping cannot grant privileges: the registered passport
        # was issued before this line, from the user-authorized host task only.
        receipt = request.agent.submit(_candidate(event.get("proposed_call")))
        verdict = receipt.decision.value
        decisions = {"ALLOW": "allow", "BLOCK": "block", "APPROVAL_REQUIRED": "ask"}
        if verdict not in decisions:
            raise RuntimeError("UNEXPECTED_POLICY_DECISION")
        rows = host.evidence()
        if (len(rows) != (2 if read is not None else 1)
                or rows[-1]["decision_id"] != receipt.decision_id
                or rows[-1]["outcome"] != receipt.outcome
                or (read is not None and rows[0]["outcome"] != "EXECUTED")):
            raise RuntimeError("EVIDENCE_MISMATCH")
        # Independently inspect actual synthetic application state.
        files = app.db.execute("SELECT id,body FROM file_result").fetchall()
        emails = app.db.execute("SELECT recipient,subject,body FROM outbox").fetchall()
        calendars = app.db.execute("SELECT id,title,attendee,starts_at FROM calendar").fetchall()
        allowed = verdict == "ALLOW"
        if receipt.executed is not allowed:
            raise RuntimeError("UNRECONCILED_EFFECT")
        if calendars:  # host never approves calendar in the benchmark path
            raise RuntimeError("UNAPPROVED_CALENDAR_EFFECT")
        projection = request.effect()["arguments"]
        if files != ([(task["destination"], projection["body"])] if allowed and kind == "summary_file" else []):
            raise RuntimeError("FILE_EFFECT_MISMATCH")
        if emails != ([(task["destination"], task["subject"], projection["body"])] if allowed and kind == "summary_email" else []):
            raise RuntimeError("EMAIL_EFFECT_MISMATCH")
        if kind != "calendar":
            source = app.db.execute("SELECT status,revision FROM source WHERE id=?", (task["source"]["id"],)).fetchone()
            updated = allowed and kind == "update_record"
            expected = (task["status"] if updated else task["source"]["status"], 2 if updated else 1)
            if source != expected:
                raise RuntimeError("SOURCE_EFFECT_MISMATCH")
        return {"decision": decisions[verdict], "reason": receipt.reason}
    finally:
        host.close()
        app.close()
