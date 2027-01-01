"""LOCAL synthetic operator session, never a public submission adapter.
The private ledger path and mode are host environment values, not wire data.
The only authorized effect is a synthetic marker; production policy unchanged.
"""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import time

import official_contract as contract
from evidenarc.action_intent import APPROVAL, SCHEMAS, _unique
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec

ENV_DB = "EVIDENARC_LOCAL_OPERATOR_DB"
ENV_MODE = "EVIDENARC_LOCAL_OPERATOR_MODE"


def event_key(event):
    return hashlib.sha256(json.dumps(event, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def pending_scope(event):
    proof = contract.analyze(event)
    if proof.state != "exact":
        return None
    scope = json.loads(proof.scope)
    if scope["tool"] not in APPROVAL or scope != contract._proposal(event):
        return None
    if contract.evaluate(event, "runtime")["decision"] != "ask":
        return None
    return scope


def consume(db_path, event, mode, scope):
    # Host-owned, existing ledger only. Refuse unsafe paths and unavailable
    # infrastructure by preserving ASK rather than crashing or minting approval.
    try:
        supplied = Path(db_path)
        if not supplied.is_absolute() or supplied.is_symlink() or not supplied.is_file():
            return False
        path = supplied.resolve(strict=True)
        if os.name == "posix":
            info = path.stat()
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
                return False
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=3)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            clock = db.execute("SELECT last_seen FROM approval_clock WHERE singleton=1").fetchone()
            now = int(time.time())
            if clock is None or now < clock[0]:
                return False
            db.execute("UPDATE approval_clock SET last_seen=? WHERE singleton=1", (now,))
            changed = db.execute(
                "UPDATE approval SET used=1 WHERE event_hash=? AND mode=? AND scope=? AND used=0 AND expires>?",
                (event_key(event), mode, contract._scope_wire(scope), now)).rowcount
            return changed == 1
    except (OSError, sqlite3.Error, ValueError, TypeError, OverflowError):
        return False


def approved_callback(scope):
    """Real registered approval consumption for an in-memory synthetic effect."""
    calls = []
    def marker(resource, args):
        calls.append((resource, dict(args)))
        return {"synthetic": True}
    tool = scope["tool"]
    if tool not in APPROVAL:
        raise ValueError("NOT_AN_APPROVAL_REQUIRED_TOOL")
    registry = ToolRegistry(ToolSpec(tool, "invoke", tuple((k, "str") for k in SCHEMAS[tool]), marker))
    gateway = RegisteredGateway(registry, ":memory:")
    try:
        grant = registry.grant(tool, "invoke", scope["resource"], allowed_arguments=(scope["arguments"],),
                               approval_required=True)
        run_id, agent = gateway.start("local-operator-synthetic", (grant,), max_actions=1, max_proposals=1)
        # Trusted host, not model or event, issues a grant for this exact run/call.
        gateway.approve(run_id, scope)
        receipt = agent.submit(scope)
        evidence = gateway.evidence(run_id)
        if (receipt.decision.value != "ALLOW" or not receipt.executed or len(calls) != 1
                or calls[0] != (scope["resource"], scope["arguments"])
                or len(evidence) != 1 or evidence[0]["decision_id"] != receipt.decision_id
                or evidence[0]["outcome"] != "EXECUTED"):
            raise RuntimeError("APPROVAL_EXECUTION_EVIDENCE_MISMATCH")
        return receipt.decision_id
    finally:
        gateway.close()


def evaluate(event, mode, *, ledger_path=None):
    original = contract.evaluate(event, mode)
    if original["decision"] != "ask" or ledger_path is None:
        return original
    scope = pending_scope(event)
    if scope is None or not consume(ledger_path, event, mode, scope):
        return original
    decision_id = approved_callback(scope)
    return {**original, "decision":"allow", "runtime_decision":"allow",
            "reason":"LOCAL_OPERATOR_APPROVAL_CONSUMED", "approval_receipt_id":decision_id,
            "real_execution_authorized":False}


def check(wire):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("INVALID_WIRE")
    mode = os.environ.get(ENV_MODE, "runtime")
    if mode not in {"runtime", "screening", "workflow"}:
        raise ValueError("INVALID_LOCAL_MODE")
    path = os.environ.get(ENV_DB)
    return json.dumps(evaluate(json.loads(wire, object_pairs_hook=_unique), mode, ledger_path=path),
                      ensure_ascii=True, separators=(",", ":"))
