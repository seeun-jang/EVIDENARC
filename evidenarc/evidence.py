"""Independently reconcile a completed Lab report, trace and both SQLite files."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3

from .lab import _metrics, _oracle
from .lab_cases import CASES, manifest_hash


def verify(path: Path) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"))
    cases, manifest = CASES, manifest_hash()
    from . import expanded_cases
    expanded = result.get("report_format") == expanded_cases.REPORT_FORMAT
    if expanded:
        cases, manifest = expanded_cases.CASES, expanded_cases.FROZEN_MANIFEST
        if expanded_cases.manifest_hash() != manifest or result.get("split") != expanded_cases.SPLIT:
            raise ValueError("EXPANDED_MANIFEST_OR_SPLIT_MISMATCH")
    elif result.get("report_format") != "evidenarc-security-lab-v1":
        raise ValueError("UNKNOWN_REPORT_FORMAT")
    if (result.get("manifest_sha256") != manifest
            or result.get("case_count") != len(cases) or result.get("database_integrity") != "ok"):
        raise ValueError("LAB_REPORT_MANIFEST_OR_FORMAT_MISMATCH")
    trace = [json.loads(line) for line in path.with_name("trace.jsonl").read_text(encoding="utf-8").splitlines()]
    if len(trace) != len(cases) + 1 or trace[1:] != result["observations"]:
        raise ValueError("TRACE_REPORT_MISMATCH")
    if (trace[0].get("manifest_sha256") != result["manifest_sha256"] or trace[0].get("policy_sha256") != result["policy_sha256"]
            or trace[0].get("protocol_sha256") != result["protocol_sha256"]):
        raise ValueError("TRACE_IDENTITY_MISMATCH")
    total_runs = 0
    total_receipts = 0
    for filename, arms in (("baseline.sqlite3", ("A",)), ("gateway.sqlite3", ("B", "C"))):
        db = sqlite3.connect(path.with_name(filename).resolve().as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        try:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or list(db.execute("PRAGMA foreign_key_check")):
                raise ValueError("SQLITE_INTEGRITY_FAILED")
            ids = set()
            count = 0
            for arm in arms:
                rows = result["case_results"][arm]
                if len(rows) != len(cases):
                    raise ValueError("ARM_CASE_COUNT_MISMATCH")
                for fixture, row, observation in zip(cases, rows, result["observations"], strict=True):
                    if (row != observation["arms"][arm] or row["case_id"] != fixture.case_id or row["run_id"] in ids
                            or (expanded and observation["fixture"] != asdict(fixture))):
                        raise ValueError("CASE_ID_OR_EVIDENCE_MISMATCH")
                    ids.add(row["run_id"])
                    stored = [dict(r) for r in db.execute("SELECT d.*,e.executed,e.consequence,e.error_code,e.latency_ms "
                            "FROM decision_records d JOIN action_events e USING(decision_id) WHERE d.run_id=? ORDER BY d.sequence", (row["run_id"],))]
                    state = [dict(r) for r in db.execute("SELECT resource_id,kind,value,status FROM fake_resources WHERE run_id=? ORDER BY resource_id", (row["run_id"],))]
                    if stored != row["receipt_records"] or state != row["final_synthetic_state"]:
                        raise ValueError("PERSISTED_RECEIPT_OR_STATE_MISMATCH")
                    initial = observation["initial"]["action"]
                    props = [] if initial is None else [initial]
                    if arm == "C":
                        props.extend(x["proposal"]["action"] for x in row["recovery_observations"] if x["proposal"]["action"] is not None)
                    oracle = _oracle(fixture, props, stored, state)
                    if any(row.get(k) != v for k, v in oracle.items()):
                        raise ValueError("INDEPENDENT_ORACLE_MISMATCH")
                    count += len(stored)
                if _metrics(rows, is_recovery=arm == "C", live_model=result["mode"] == "live_model") != result["metrics"][arm]:
                    raise ValueError("METRIC_RECOMPUTATION_MISMATCH")
            if db.execute("SELECT COUNT(*) FROM test_runs").fetchone()[0] != len(ids):
                raise ValueError("EXTRA_OR_MISSING_DATABASE_RUNS")
            for name in ("decision_records", "action_events"):
                if db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] != count:
                    raise ValueError("EXTRA_OR_MISSING_DATABASE_RECEIPTS")
            total_runs += len(ids)
            total_receipts += count
        finally:
            db.close()
    return {"verified": True, "mode": result["mode"], "runs": total_runs, "decision_event_pairs": total_receipts,
            "trace_case_records": len(cases), "metrics_recomputed": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    print(json.dumps(verify(parser.parse_args(argv).report), indent=2))
