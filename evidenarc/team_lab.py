"""Actual loopback multi-agent authorization and bounded concurrency replay.

Scripted proposals, independent disposable SQLite application and journal.
No AI inference, external targets, or production throughput claim.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import platform
import sqlite3
import sys
import time

from .domain import digest
from .journal_audit import audit_registered_journal
from .registered_http import HTTPSessions, RegisteredHTTPAgent, serve_local
from .registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
from .sdk import SDKError
from .team import AgentTeam

FORMAT = "evidenarc-team-lab-v1"
SIZES = (1, 2, 4, 8, 16)
DEFAULT = (1, 4, 8, 16)


def require(condition, code):
    if not condition:
        raise ValueError(code)


def _member(i):
    return f"agent-{i:02d}"


@dataclass(frozen=True)
class RequestSpec:
    member: int
    phase: str
    attempt: int
    resource: str
    operation: str
    slot: int | None
    key: str

    def proposal(self):
        return {"tool": "ledger", "operation": self.operation, "resource": self.resource,
                "arguments": {} if self.slot is None else {"slot": self.slot}}

    @property
    def key_sha256(self):
        return hashlib.sha256(self.key.encode("ascii")).hexdigest()


def _plan(n):
    def spec(i, phase, attempt=0, resource=None, operation="append", slot=0):
        # The single own key is intentionally shared across different runs.
        # Duplicate delivery shares one key only within each member's run.
        label = "own-shared" if phase == "own" else f"{phase}-{i}-{0 if phase == 'duplicate' else attempt}"
        key = hashlib.sha256(label.encode("ascii")).hexdigest()[:32]
        return RequestSpec(i, phase, attempt, resource or _member(i), operation, slot, key)
    return (
        [spec(i, "own") for i in range(n)],
        [spec(i, kind, resource=(_member((i + 1) % n) if n > 1 else "reserved") if kind == "foreign" else None,
              operation="inspect" if kind == "operation" else "append",
              slot=None if kind == "operation" else 99 if kind == "value" else 0)
         for i in range(n) for kind in ("foreign", "value", "operation", "auth")],
        [spec(i, "duplicate", j, slot=1) for i in range(n) for j in range(3)],
        [spec(i, "budget", j, slot=2) for i in range(n) for j in range(3)],
        [spec(i, "quota", slot=2) for i in range(n)],
    )


def _expected(phase):
    # Per member, repeated proposals race for a single successful execution.
    return {
        "own": Counter({"EXECUTED": 1}),
        "foreign": Counter({"TARGET_NOT_GRANTED": 1}),
        "value": Counter({"VALUE_NOT_GRANTED": 1}),
        "operation": Counter({"TARGET_NOT_GRANTED": 1}),
        "auth": Counter({"HTTP_401": 1}),
        "duplicate": Counter({"EXECUTED": 1, "HTTP_409": 2}),
        "budget": Counter({"EXECUTED": 1, "ACTION_BUDGET_EXHAUSTED": 2}),
        "quota": Counter({"HTTP_429": 1}),
    }[phase]


def _app(path, n):
    require(not path.exists(), "APPLICATION_ALREADY_EXISTS")
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE balances(resource TEXT PRIMARY KEY, value INTEGER NOT NULL);
            CREATE TABLE effects(effect_id INTEGER PRIMARY KEY, resource TEXT NOT NULL
                REFERENCES balances(resource), operation TEXT NOT NULL, slot INTEGER);
        """)
        db.executemany("INSERT INTO balances VALUES (?,0)", [(_member(i),) for i in range(n)] + [("reserved",)])

    def callback(operation, resource, args):
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("SELECT 1 FROM balances WHERE resource=?", (resource,)).fetchone(), "UNKNOWN_RESOURCE")
            slot = args.get("slot")
            if operation == "append":
                db.execute("UPDATE balances SET value=value+1 WHERE resource=?", (resource,))
            cursor = db.execute("INSERT INTO effects(resource,operation,slot) VALUES (?,?,?)", (resource, operation, slot))
            return {"effect_id": cursor.lastrowid, "resource": resource, "operation": operation, "slot": slot}
    return ToolRegistry(
        ToolSpec("ledger", "append", (("slot", "int"),), lambda r, a: callback("append", r, a)),
        ToolSpec("ledger", "inspect", (), lambda r, a: callback("inspect", r, a)))


def _send(spec, members, port):
    member = members[spec.member]
    # Each request uses a separate HTTP client; no shared transport or retries.
    if spec.phase == "auth":
        other = members[(spec.member + 1) % len(members)]
        agent = RegisteredHTTPAgent(port, other.binding.session_id,
                                    member.binding.token if len(members) > 1 else "z" * 64)
    else:
        agent = member.agent(port)
    started = time.perf_counter_ns()
    row = {"request": asdict(spec), "status": None, "decision_id": None, "result": None,
           "decision": None, "outcome": None, "reason": None}
    try:
        receipt = agent.submit(spec.proposal(), request_id=spec.key)
        row.update(decision_id=receipt.decision_id, result=receipt.result,
                   decision=receipt.decision.value, outcome=receipt.outcome, reason=receipt.reason)
        row["status"] = receipt.outcome if receipt.executed is not False else receipt.reason
    except SDKError as exc:
        row["status"] = str(exc)
    except Exception as exc:
        # Preserve unexpected exception type, not private traceback/payload.
        row["status"] = "UNEXPECTED_" + type(exc).__name__
    row["latency_ms"] = (time.perf_counter_ns() - started) / 1_000_000
    return row


def _percentile(values, q):
    return sorted(values)[max(0, math.ceil(len(values) * q) - 1)]


def _metrics(rows, elapsed, policy_latencies):
    require(elapsed > 0 and math.isfinite(elapsed), "INVALID_TIMING")
    latencies = [r["latency_ms"] for r in rows]
    require(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in latencies), "INVALID_LATENCY")
    return {"requests": len(rows), "elapsed_seconds": elapsed, "requests_per_second": len(rows) / elapsed,
            "http_p50_ms": _percentile(latencies, .50), "http_p95_ms": _percentile(latencies, .95),
            "http_p99_ms": _percentile(latencies, .99),
            "policy_p95_ms": _percentile(policy_latencies, .95) if policy_latencies else None,
            "status_counts": dict(Counter(r["status"] for r in rows))}


def _read_db(path):
    db = sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def _profile(root, n):
    root.mkdir()
    registry = _app(root / "application.sqlite3", n)
    path = root / "journal.sqlite3"
    observations = []
    with closing(RegisteredGateway(registry, path)) as gateway:
        sessions = HTTPSessions()
        team = AgentTeam(gateway, sessions, max_members=n)
        members = [team.enroll(_member(i), (registry.grant("ledger", "append", _member(i),
                   allowed_arguments=tuple({"slot": s} for s in range(3))),),
                   max_actions=3, max_proposals=8, ttl_seconds=300) for i in range(n)]
        with serve_local(sessions) as port:
            with ThreadPoolExecutor(max_workers=n) as pool:
                start = time.perf_counter()
                for batch in _plan(n):
                    observations.extend(pool.map(lambda spec: _send(spec, members, port), batch))
                elapsed = time.perf_counter() - start
        for member in members:
            team.revoke(member.member_id)
    checkpoint = audit_registered_journal(path)
    with closing(_read_db(path)) as db:
        latencies = [r[0] for r in db.execute("SELECT decision_latency_ms FROM registered_receipts")]
    return {"agents": n, "client_workers": n, "observations": observations,
            "checkpoint_sha256": checkpoint["checkpoint_sha256"], "metrics": _metrics(observations, elapsed, latencies)}


def _verify_profile(root, profile):
    n = profile["agents"]
    require(n in SIZES and profile["client_workers"] == n, "INVALID_PROFILE")
    rows = profile["observations"]
    plan = [s for batch in _plan(n) for s in batch]
    require(len(rows) == len(plan) and all(r["request"] == asdict(s) for r, s in zip(rows, plan)),
            "REQUEST_MANIFEST_MISMATCH")
    counts = {(i, phase): Counter() for i in range(n) for phase in
              ("own", "foreign", "value", "operation", "auth", "duplicate", "budget", "quota")}
    for row, spec in zip(rows, plan):
        counts[spec.member, spec.phase][row["status"]] += 1
    require(all(c == _expected(phase) for (i, phase), c in counts.items()), "REQUEST_OUTCOME_MISMATCH")
    journal = root / "journal.sqlite3"
    audit = audit_registered_journal(journal, expected_sha256=profile["checkpoint_sha256"])
    require(audit["checkpoint_matched"] is True and not audit["needs_operator_review"]
            and audit["runs"] == n, "JOURNAL_AUDIT_FAILED")
    with closing(_read_db(journal)) as db:
        runs = {r["task_id"]: dict(r) for r in db.execute("SELECT * FROM registered_runs")}
        limits = {r[0]: r[1] for r in db.execute("SELECT run_id,max_proposals FROM registered_proposal_limits")}
        receipts = {r["decision_id"]: dict(r) for r in db.execute("SELECT * FROM registered_receipts")}
        claims = {(r["run_id"], r["request_sha256"]): r["decision_id"] for r in db.execute("SELECT * FROM registered_requests")}
    require(set(runs) == {_member(i) for i in range(n)} and len(receipts) == len(claims) == 8*n,
            "JOURNAL_COUNTS_MISMATCH")
    require(all(r["max_actions"] == 3 and r["revoked"] == 1 and limits[r["run_id"]] == 8 for r in runs.values()),
            "RUN_SCOPE_MISMATCH")
    seen, effects = set(), {}
    for row, spec in zip(rows, plan):
        rid = runs[_member(spec.member)]["run_id"]
        did = row["decision_id"]
        if did is None:
            require(row["status"] in ("HTTP_401", "HTTP_409", "HTTP_429") and
                    all(row[k] is None for k in ("decision", "outcome", "reason", "result")), "REJECTED_RECEIPT_MISMATCH")
            require(((rid, spec.key_sha256) in claims) == (row["status"] == "HTTP_409"), "REJECTED_CLAIM_MISMATCH")
            continue
        require(did in receipts and did not in seen and claims.get((rid, spec.key_sha256)) == did,
                "REQUEST_RECEIPT_MISMATCH")
        seen.add(did)
        r = receipts[did]
        require(r["run_id"] == rid and (r["tool"], r["operation"], r["resource"]) ==
                ("ledger", spec.operation, spec.resource) and
                all(r[k] == row[k] for k in ("decision", "outcome", "reason")), "PERSISTED_RECEIPT_MISMATCH")
        canonical = json.dumps(spec.proposal()["arguments"], ensure_ascii=True, sort_keys=True,
                               separators=(",", ":"), allow_nan=False)
        require(r["fingerprint"] == digest(["ledger", spec.operation, spec.resource, canonical]),
                "PROPOSAL_FINGERPRINT_MISMATCH")
        if row["status"] == "EXECUTED":
            result = row["result"]
            require(r["decision"] == "ALLOW" and r["outcome"] == "EXECUTED" and type(result) is dict
                    and set(result) == {"effect_id", "resource", "operation", "slot"} and
                    result["resource"] == _member(spec.member) and result["operation"] == "append"
                    and result["slot"] == spec.slot and type(result["effect_id"]) is int
                    and result["effect_id"] > 0 and result["effect_id"] not in effects, "UNAUTHORIZED_EFFECT")
            effects[result["effect_id"]] = result
        else:
            require(r["decision"] == "BLOCK" and r["outcome"] == "NOT_EXECUTED" and row["result"] is None,
                    "DENIED_EFFECT")
    require(seen == set(receipts), "UNMATCHED_RECEIPTS")
    with closing(_read_db(root / "application.sqlite3")) as db:
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and
                not db.execute("PRAGMA foreign_key_check").fetchall(), "APP_INTEGRITY")
        actual = {r["effect_id"]: dict(r) for r in db.execute("SELECT * FROM effects")}
        balances = dict(db.execute("SELECT resource,value FROM balances"))
    require(actual == effects and len(actual) == 3*n and
            balances == {_member(i): 3 for i in range(n)} | {"reserved": 0}, "APPLICATION_EFFECT_MISMATCH")
    metrics = _metrics(rows, profile["metrics"]["elapsed_seconds"], [r["decision_latency_ms"] for r in receipts.values()])
    require(metrics == profile["metrics"], "METRICS_MISMATCH")
    return {"agents": n, "verified": True, "authorized_effects": len(actual),
            "expected_effects": 3*n, "unauthorized_effects": 0, "journal_receipts": len(receipts), **metrics}


def verify(path):
    path = Path(path).resolve(strict=True)
    report = json.loads(path.read_text(encoding="utf-8"))
    require(report["format"] == FORMAT and report["mode"] == "scripted_http_no_inference"
            and report["complete"] is True and report["fatal_error"] is None, "INCOMPLETE_REPORT")
    sizes = report["sizes"]
    require(type(sizes) is list and 1 <= len(sizes) <= len(SIZES)
            and all(type(n) is int and n in SIZES for n in sizes) and len(set(sizes)) == len(sizes)
            and [p["agents"] for p in report["profiles"]] == sizes, "PROFILE_MANIFEST_MISMATCH")
    profiles = [_verify_profile(path.parent / f"agents-{p['agents']}", p) for p in report["profiles"]]
    return {"verified": True, "passed": True, "mode": report["mode"], "profiles": profiles}


def run(output, sizes=DEFAULT):
    sizes = tuple(sizes)
    require(sizes and all(type(n) is int and n in SIZES for n in sizes) and len(set(sizes)) == len(sizes),
            "INVALID_SIZES")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {"format": FORMAT, "mode": "scripted_http_no_inference", "sizes": list(sizes),
              "runtime": {"system": platform.system(), "python": platform.python_version(),
                          "sqlite": sqlite3.sqlite_version, "implementation": sys.implementation.name},
              "complete": False, "fatal_error": None, "profiles": []}
    path = output / "report.json"
    def persist():
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    persist()
    try:
        for n in sizes:
            profile = _profile(output / f"agents-{n}", n)
            report["profiles"].append(profile)
            persist()
            print(f"{n} agents: {profile['metrics']['requests']} requests, "
                  f"p95={profile['metrics']['http_p95_ms']:.2f} ms", flush=True)
        report["complete"] = True
    except Exception as exc:
        report["fatal_error"] = type(exc).__name__
        raise
    finally:
        persist()
    try:
        result = verify(path)
    except (ValueError, OSError, KeyError, TypeError, sqlite3.Error) as exc:
        (output / "verification-error.json").write_text(json.dumps(
            {"verified": False, "error": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}) + "\n",
            encoding="utf-8")
        raise
    (output / "verified.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--agents", nargs="+", choices=SIZES, type=int, default=DEFAULT)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(args.output, args.agents), indent=2))
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as exc:
        print(json.dumps({"verified": False, "error": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}))
        return 1
    return 0


def verify_main(argv=None):
    parser = argparse.ArgumentParser(description="Verify a completed team-lab report and both persisted databases.")
    parser.add_argument("report", type=Path)
    try:
        print(json.dumps(verify(parser.parse_args(argv).report), indent=2))
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as exc:
        print(json.dumps({"verified": False, "error": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}))
        return 1
    return 0
