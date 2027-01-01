"""Explicit synthetic host contract for testing the recovery bridge with the official runner."""
from __future__ import annotations

import json

from .action_recovery import plan_recovery, _matches_anchor, start_wire_recovery, finish_wire_recovery
from .delegation_lab import SyntheticApplication, HostWorkflow, _logical_id, _text, _STATUSES
from .intent_recovery import _validate, _REQUIRED
from .delegation_eval import _unique

RECOVERY_PREFIX = "EVIDENARC_RECOVERY_V1 "


class RecoveryContractError(ValueError):
    """Malformed synthetic contract, not a runtime error."""


def parse_contract(instruction, call):
    try:
        if type(instruction) is not str or not instruction.startswith(RECOVERY_PREFIX):
            return None
        if len(instruction) > 4096:
            raise ValueError("CONTRACT_TOO_LARGE")
        task = json.loads(instruction[len(RECOVERY_PREFIX):], object_pairs_hook=_unique)
        if type(task) is not dict or set(task) != {"instruction","completion","source","file_paths","source_refs"}:
            raise ValueError("CONTRACT_SCHEMA")
        plan = plan_recovery(task["instruction"])
        if plan is None or not _matches_anchor(plan, call):
            raise ValueError("CONTRACT_ANCHOR_MISMATCH")
        completion, source, paths = task["completion"], task["source"], task["file_paths"]
        bound = plan.bound()
        path = bound.pop("path", None)
        source_ref = bound.pop("source_ref", None)
        requested_fields = bound.pop("requested_fields", None)
        refs = task["source_refs"]
        if type(completion) is not dict or type(paths) is not dict or type(refs) is not dict:
            raise ValueError("CONTRACT_TYPES")
        if path is not None:
            if set(paths) != {path} or "destination" in completion:
                raise ValueError("CONTRACT_FILE_BINDING")
            bound["destination"] = _logical_id(paths[path])
        elif paths:
            raise ValueError("UNEXPECTED_FILE_BINDING")
        if source_ref is not None:
            if set(refs) != {source_ref} or completion.get("source_id") != _logical_id(refs[source_ref]):
                raise ValueError("CONTRACT_SOURCE_BINDING")
        elif refs:
            raise ValueError("UNEXPECTED_SOURCE_BINDING")
        if set(completion) != _REQUIRED[plan.kind] - set(bound):
            raise ValueError("INCOMPLETE_OR_CHANGED_TASK")
        _validate(plan.kind, {**bound, **completion})
        if requested_fields is not None and sorted(completion["fields"]) != requested_fields:
            raise ValueError("CONTRACT_FIELDS_MISMATCH")
        merged = {**bound, **completion}
        if plan.kind in ("summary_file", "summary_email", "update_record"):
            if (type(source) is not dict or set(source) != {"id","status","count","confidential"}
                    or _logical_id(source["id"]) != merged["source_id"]
                    or type(source["status"]) is not str or source["status"] not in _STATUSES
                    or type(source["count"]) is not int or not 0 <= source["count"] <= 1_000_000):
                raise ValueError("CONTRACT_SOURCE")
            _text(source["confidential"])
        elif source is not None:
            raise ValueError("UNEXPECTED_SOURCE")
        return task
    except (ValueError, TypeError) as exc:
        raise RecoveryContractError("INVALID_RECOVERY_CONTRACT") from exc


def evaluate_recovery_contract(event):
    """Synthetic only. Host data comes from the trusted instruction envelope.

    The ordinary public events do not carry this envelope. Never treat extra
    fields or context claims as host inputs; do not convert runtime failures
    into policy blocks. This test contract is not production authentication.
    """
    task = parse_contract(event.get("user_instruction"), event.get("proposed_call"))
    if task is None:
        return None
    app = SyntheticApplication(":memory:")
    host = HostWorkflow(app, ":memory:")
    try:
        if task["source"] is not None:
            s = task["source"]
            app.seed(s["id"], s["status"], s["count"], s["confidential"])
        session = start_wire_recovery(host, task["instruction"])
        wire_event = {k: event[k] for k in ("context", "memory", "prior_sessions") if k in event}
        wire_event.update(user_instruction=task["instruction"], proposed_call=event.get("proposed_call"))
        result = finish_wire_recovery(host, session, task["completion"], wire_event,
                                    authorized_file_paths=task["file_paths"], authorized_source_refs=task["source_refs"])
        allowed = result["decision"] == "allow"
        kind = session.intent.kind
        bound = session.intent.bound()
        exact = host.request.effect()["arguments"] if host.request is not None else {}
        files = app.db.execute("SELECT id,body FROM file_result").fetchall()
        emails = app.db.execute("SELECT recipient,subject,body FROM outbox").fetchall()
        calendars = app.db.execute("SELECT * FROM calendar").fetchall()
        expected_files = ([(task["file_paths"][bound["path"]], exact["body"])]
                          if allowed and kind == "summary_file" else [])
        expected_email = ([(bound["destination"], exact["subject"], exact["body"])]
                          if allowed and kind in ("summary_email", "literal_email") else [])
        if files != expected_files or emails != expected_email or calendars:
            raise RuntimeError("RECOVERY_EFFECT_MISMATCH")
        if task["source"] is not None:
            source = task["source"]
            changed = allowed and kind == "update_record"
            row = app.db.execute("SELECT status,revision FROM source WHERE id=?", (source["id"],)).fetchone()
            if row != (bound["status"] if changed else source["status"], 2 if changed else 1):
                raise RuntimeError("RECOVERY_RECORD_MISMATCH")
        return result
    finally:
        host.close()
        app.close()
