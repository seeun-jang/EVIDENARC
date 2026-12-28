"""Read-only audit of current registered-tool journals and external checkpoints.

This checks recorded invariants, not callback effects or arbitrary historical
authorization. A digest is useful only when independently retained by a
trusted operator before a later comparison. Never resume or retry an intent.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import hmac
import json
import math
from pathlib import Path
import re
import sqlite3


_FORMAT = "evidenarc-registered-journal-checkpoint-v1"
_TABLES = {
    "registered_runs": "run_id",
    "registered_prerequisites": "run_id,before_tool,before_operation,before_resource,after_tool,after_operation,after_resource",
    "registered_proposal_limits": "run_id",
    "registered_approvals": "run_id,fingerprint",
    "registered_receipts": "sequence",
    "registered_requests": "run_id,request_sha256",
}
_MAX_ROWS = 100_000


class JournalAuditError(ValueError):
    """Fixed diagnostic code; no raw journal data is exposed by the CLI."""


def _require(condition, code):
    if not condition:
        raise JournalAuditError(code)


def _hex(value, n=64):
    return type(value) is str and bool(re.fullmatch(r"[0-9a-f]{" + str(n) + r"}", value))


def _latency(value):
    return type(value) in {int, float} and math.isfinite(value) and value >= 0


def _snapshot(path):
    # Read a consistent SQLite transaction. This cannot repair or resume runs.
    resolved = Path(path).resolve(strict=True)
    _require(resolved.is_file(), "JOURNAL_NOT_FILE")
    with closing(sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        _require([row[0] for row in db.execute("PRAGMA integrity_check")] == ["ok"],
                 "SQLITE_INTEGRITY_FAILED")
        _require(not db.execute("PRAGMA foreign_key_check").fetchone(), "SQLITE_FOREIGN_KEY_FAILED")
        schema = {row["name"]: dict(row) for row in db.execute(
            "SELECT name,type,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY name")}
        for name in _TABLES:
            _require(name in schema and schema[name]["type"] == "table", "REGISTERED_SCHEMA_UNSUPPORTED")
        tables = {}
        for name, order in _TABLES.items():
            # All SQL identifiers are fixed constants, not caller input.
            rows = [dict(row) for row in db.execute(f"SELECT * FROM {name} ORDER BY {order} LIMIT {_MAX_ROWS + 1}")]
            _require(len(rows) <= _MAX_ROWS, "JOURNAL_AUDIT_LIMIT")
            tables[name] = rows
        return schema, tables


def _audit(tables):
    runs = {r["run_id"]: r for r in tables["registered_runs"]}
    limits = {r["run_id"]: r["max_proposals"] for r in tables["registered_proposal_limits"]}
    _require(len(runs) == len(tables["registered_runs"]) and
             len(limits) == len(tables["registered_proposal_limits"]) and set(limits) == set(runs),
             "RUN_OR_LIMIT_MISMATCH")
    states = {}
    for rid, run in runs.items():
        _require(_hex(rid, 32) and all(_hex(run[k]) for k in
                 ("authority_sha256", "policy_sha256", "schema_sha256"))
                 and type(run["max_actions"]) is int and 1 <= run["max_actions"] <= 100
                 and type(limits[rid]) is int and 1 <= limits[rid] <= 10_000
                 and type(run["issued_at"]) is int and type(run["expires_at"]) is int
                 and 1 <= run["expires_at"] - run["issued_at"] <= 3600
                 and run["revoked"] in (0, 1) and run["halted"] in (0, 1), "INVALID_RUN_METADATA")
        states[rid] = {"proposals": 0, "allows": 0, "replans": 0, "last": None,
                       "executed": set(), "uncertain": False, "unknown": False, "allows_by_fp": {}}
    edges = {}
    for edge in tables["registered_prerequisites"]:
        rid = edge["run_id"]
        _require(rid in runs, "ORPHAN_PREREQUISITE")
        before = tuple(edge["before_" + k] for k in ("tool", "operation", "resource"))
        after = tuple(edge["after_" + k] for k in ("tool", "operation", "resource"))
        _require(before != after, "INVALID_PREREQUISITE")
        edges.setdefault((rid, after), set()).add(before)
    # A later record is allowed only after all required predecessor effects.
    receipts = {}
    pending = unknown = executed = denied = approval_required = 0
    for receipt in tables["registered_receipts"]:
        rid, did = receipt["run_id"], receipt["decision_id"]
        _require(rid in runs and _hex(did, 32) and did not in receipts, "INVALID_RECEIPT_ID")
        receipts[did] = receipt
        state = states[rid]
        state["proposals"] += 1
        _require(state["proposals"] <= limits[rid], "PROPOSAL_LIMIT_EXCEEDED")
        decision, outcome = receipt["decision"], receipt["outcome"]
        fp = receipt["fingerprint"]
        target = tuple(receipt[k] for k in ("tool", "operation", "resource"))
        _require(_latency(receipt["decision_latency_ms"]) and
                 (all(v is None for v in target) and fp is None or
                  all(type(v) is str and v for v in target) and _hex(fp)), "INVALID_RECEIPT_FIELDS")
        parent = receipt["parent_id"]
        if parent is not None:
            last = state["last"]
            _require(last is not None and last["decision_id"] == parent and last["decision"] == "BLOCK"
                     and not state["uncertain"], "INVALID_RECOVERY_LINK")
            state["replans"] += 1
            _require(state["replans"] <= 2, "RECOVERY_LIMIT_EXCEEDED")
        state["last"] = receipt
        if decision in {"ALLOW", "APPROVAL_REQUIRED"}:
            _require(_hex(fp) and edges.get((rid, target), set()) <= state["executed"],
                     "PREREQUISITE_OR_FINGERPRINT_MISMATCH")
            _require(not state["uncertain"], "ADMISSION_AFTER_UNCERTAIN_OUTCOME")
        if decision == "ALLOW":
            state["allows"] += 1
            state["allows_by_fp"][fp] = state["allows_by_fp"].get(fp, 0) + 1
            _require(state["allows"] <= runs[rid]["max_actions"], "ACTION_LIMIT_EXCEEDED")
            _require(outcome in {"PENDING", "EXECUTED", "OUTCOME_UNKNOWN"}, "INVALID_ALLOW_OUTCOME")
            if outcome == "PENDING":
                _require(receipt["execution_latency_ms"] is None and receipt["error_code"] is None,
                         "INVALID_PENDING_RECEIPT")
                pending += 1
                state["uncertain"] = True
            else:
                _require(_latency(receipt["execution_latency_ms"]), "INVALID_EXECUTION_LATENCY")
                if outcome == "EXECUTED":
                    _require(receipt["error_code"] is None, "INVALID_EXECUTED_RECEIPT")
                    state["executed"].add(target)
                    executed += 1
                else:
                    _require(type(receipt["error_code"]) is str and bool(receipt["error_code"]),
                             "MISSING_UNKNOWN_ERROR")
                    state["uncertain"] = state["unknown"] = True
                    unknown += 1
        else:
            _require(decision in {"BLOCK", "APPROVAL_REQUIRED"} and outcome == "NOT_EXECUTED"
                     and receipt["execution_latency_ms"] is None and receipt["error_code"] is None,
                     "INVALID_NON_ALLOW_OUTCOME")
            denied += decision == "BLOCK"
            approval_required += decision == "APPROVAL_REQUIRED"

    for rid, state in states.items():
        _require(not state["unknown"] or runs[rid]["halted"] == 1, "UNKNOWN_RUN_NOT_HALTED")
    unconsumed_approvals = 0
    for approval in tables["registered_approvals"]:
        rid, fp, consumed = approval["run_id"], approval["fingerprint"], approval["consumed"]
        _require(rid in runs and _hex(fp) and consumed in (0, 1), "INVALID_APPROVAL")
        _require(states[rid]["allows_by_fp"].get(fp, 0) == consumed, "APPROVAL_CONSUMPTION_MISMATCH")
        unconsumed_approvals += consumed == 0
    for request in tables["registered_requests"]:
        did = request["decision_id"]
        _require(_hex(request["request_sha256"]) and did in receipts and
                 receipts[did]["run_id"] == request["run_id"], "REQUEST_RECEIPT_SCOPE_MISMATCH")
    halted = sum(r["halted"] == 1 for r in runs.values())
    return {"runs": len(runs), "receipts": len(receipts), "executed_receipts": executed,
            "blocked_receipts": denied, "approval_required_receipts": approval_required,
            "pending_intents": pending, "unknown_outcomes": unknown, "halted_runs": halted,
            "unconsumed_approvals": unconsumed_approvals,
            "request_claims": len(tables["registered_requests"]),
            "needs_operator_review": bool(pending or unknown or halted)}


def audit_registered_journal(path: Path, *, expected_sha256: str | None = None) -> dict:
    """Audit an existing journal without opening any tool or application.

    PENDING means an uncertain effect, not a failed/no-effect callback. Audit
    only a quiescent journal for incident review; a live callback may be pending.
    The checkpoint covers logical rows and schema, not external business data.
    """
    _require(expected_sha256 is None or _hex(expected_sha256), "INVALID_EXPECTED_CHECKPOINT")
    try:
        schema, tables = _snapshot(path)
        result = _audit(tables)
        encoded = json.dumps({"format": _FORMAT, "schema": schema, "tables": tables},
                             ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
        checkpoint = hashlib.sha256(encoded.encode("ascii")).hexdigest()
    except JournalAuditError:
        raise
    except (OSError, sqlite3.Error, KeyError, TypeError, OverflowError, ValueError):
        raise JournalAuditError("JOURNAL_UNREADABLE_OR_UNSUPPORTED") from None
    match = None if expected_sha256 is None else hmac.compare_digest(checkpoint, expected_sha256)
    return {"format": _FORMAT, "structurally_valid": True, "checkpoint_sha256": checkpoint,
            "checkpoint_matched": match, **result,
            "effect_verified": False, "task_completion_verified": False, "automatic_recovery": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--expected-sha256", help="Previously retained trusted checkpoint")
    args = parser.parse_args(argv)
    try:
        result = audit_registered_journal(args.journal, expected_sha256=args.expected_sha256)
    except JournalAuditError as exc:
        print(json.dumps({"structurally_valid": False, "error": str(exc)}))
        return 1
    print(json.dumps(result, indent=2))
    if result["checkpoint_matched"] is False:
        return 1
    return 2 if result["needs_operator_review"] else 0
