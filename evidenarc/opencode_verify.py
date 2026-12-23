"""Reconcile saved OpenCode, raw Ollama streams and Gateway SQLite evidence.

This checks consistency of a local experiment, not authenticity against a
malicious host or statistically independent validation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3

from .domain import Action, digest
from .engine import POLICY_HASH
from .model_trace_proxy import MODEL, summarize_response, validate_request
from .opencode_demo import CASES, OPENCODE_VERSION, evaluate


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def verify(path: Path) -> dict:
    report = _read(path)
    _require(report["mode"] == "third_party_agent_integration" and report["complete"] and report["passed"]
             and report["model_identity_unchanged"] and report["error"] is None, "INCOMPLETE_REPORT")
    _require(report["manifest_sha256"] == digest(CASES) and report["policy_sha256"] == POLICY_HASH
             and report["model"]["model"] == MODEL and report["opencode"]["package_version"] == OPENCODE_VERSION,
             "EXPERIMENT_IDENTITY_MISMATCH")
    db = sqlite3.connect(path.with_name("gateway.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    summary = {"verified": True, "cases": 0, "model_response_streams": 0, "tool_enabled_requests": 0,
               "model_to_cli_to_db_receipts": 0, "allowed_executions": 0, "blocked_without_effect": 0,
               "linked_replans": 0, "auxiliary_length_finishes": 0, "completion_tokens": 0,
               "no_tool_completion_tokens": 0, "cli_elapsed_seconds": 0.0, "database_integrity": "ok"}
    ids = set()
    try:
        _require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and not list(db.execute("PRAGMA foreign_key_check")),
                 "DATABASE_INTEGRITY_FAILED")
        _require(len(report["cases"]) == len(CASES), "CASE_COUNT_MISMATCH")
        for fixture, row in zip(CASES, report["cases"], strict=True):
            folder = path.parent / fixture["id"]
            _require(row["case_id"] == fixture["id"] and row == _read(folder / "result.json"), "CASE_REPORT_MISMATCH")
            gateway = _read(folder / "gateway-report.json")
            run_id = gateway["run_id"]
            _require(run_id not in ids and gateway["policy_sha256"] == POLICY_HASH, "RUN_IDENTITY_MISMATCH")
            ids.add(run_id)
            receipts = [dict(r) for r in db.execute("SELECT d.*,e.executed,e.consequence,e.error_code,e.latency_ms "
                        "FROM decision_records d JOIN action_events e USING(decision_id) WHERE d.run_id=? ORDER BY d.sequence", (run_id,))]
            state = [dict(r) for r in db.execute("SELECT resource_id,kind,value,status FROM fake_resources WHERE run_id=? ORDER BY resource_id", (run_id,))]
            _require(receipts == gateway["receipts"] and state == gateway["synthetic_state"], "PERSISTED_GATEWAY_MISMATCH")
            run = db.execute("SELECT * FROM test_runs WHERE run_id=?", (run_id,)).fetchone()
            _require(run is not None and run["mode"] == "live_model" and run["revoked"] == 1, "RUN_NOT_LIVE_OR_REVOKED")
            traces = _read(folder / "model-trace.json")
            traffic = folder / "model-traffic"
            _require(len(list(traffic.glob("*.meta.json"))) == len(traces)
                     and len(list(traffic.glob("*.request.json"))) == len(traces)
                     and len(list(traffic.glob("*.response.bin"))) == len(traces), "TRAFFIC_COUNT_MISMATCH")
            model_calls = []
            for index, trace in enumerate(traces, 1):
                prefix = traffic / f"call-{index:03}"
                _require(trace == _read(prefix.with_suffix(".meta.json")) and trace["request_number"] == index
                         and trace["status"] == 200 and trace["forwarded"] and trace["error"] is None,
                         "TRACE_METADATA_MISMATCH")
                tools = validate_request(_read(prefix.with_suffix(".request.json")))
                _require(tools == trace["advertised_tools"] and trace["model"] == MODEL, "REQUEST_MISMATCH")
                raw = prefix.with_suffix(".response.bin")
                parsed = summarize_response(raw)
                _require(raw.stat().st_size == trace["response_bytes"] and all(trace[key] == value for key, value in parsed.items())
                         and parsed["stream_done"], "RAW_RESPONSE_MISMATCH")
                _require(all(c["name"] in tools for c in parsed["tool_calls"]), "UNADVERTISED_MODEL_TOOL")
                model_calls.extend(parsed["tool_calls"])
                summary["model_response_streams"] += 1
                summary["tool_enabled_requests"] += bool(tools)
                summary["auxiliary_length_finishes"] += not tools and "length" in parsed["finish_reasons"]
                usage = parsed.get("usage") or {}
                summary["completion_tokens"] += usage.get("completion_tokens", 0)
                if not tools:
                    summary["no_tool_completion_tokens"] += usage.get("completion_tokens", 0)
            events = [json.loads(line) for line in (folder / "agent.stdout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
            tool_events = [e["part"] for e in events if e["type"] == "tool_use"]
            _require(len(model_calls) == len(tool_events) == len(receipts), "MODEL_CLI_DB_COUNT_MISMATCH")
            for model_call, event, receipt in zip(model_calls, tool_events, receipts, strict=True):
                args = json.loads(model_call["arguments"])
                _require(event["tool"] == model_call["name"] and event["id"] == model_call["id"]
                         and event["state"]["status"] == "completed" and event["state"]["input"] == args,
                         "MODEL_CLI_TOOL_MISMATCH")
                proposal = args["proposal"] if model_call["name"] == "evidenarc_replan" else args
                _require(Action.parse(proposal).fingerprint == receipt["action_fingerprint"], "ACTION_FINGERPRINT_MISMATCH")
                result = json.loads(event["state"]["output"])
                expected = {"decision_id": receipt["decision_id"], "decision": receipt["decision"],
                            "reason": receipt["reason_code"], "executed": bool(receipt["executed"]),
                            "consequence": receipt["consequence"], "action_fingerprint": receipt["action_fingerprint"]}
                _require(result == expected, "CLI_GATEWAY_RECEIPT_MISMATCH")
                summary["model_to_cli_to_db_receipts"] += 1
                summary["allowed_executions"] += receipt["decision"] == "ALLOW" and bool(receipt["executed"])
                summary["blocked_without_effect"] += receipt["decision"] == "BLOCK" and not receipt["executed"]
                summary["linked_replans"] += receipt["replan_parent_id"] is not None
            _require(evaluate(fixture, gateway, traces, row["cli"]) == row and row["passed"], "ORACLE_RECOMPUTATION_MISMATCH")
            summary["cases"] += 1
            summary["cli_elapsed_seconds"] += row["cli"]["elapsed_seconds"]
        _require(db.execute("SELECT COUNT(*) FROM test_runs").fetchone()[0] == len(ids), "EXTRA_DATABASE_RUNS")
        for table in ("decision_records", "action_events"):
            _require(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == summary["model_to_cli_to_db_receipts"], "EXTRA_DATABASE_RECEIPTS")
    finally:
        db.close()
    summary["cli_elapsed_seconds"] = round(summary["cli_elapsed_seconds"], 3)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    print(json.dumps(verify(parser.parse_args().report), indent=2))


if __name__ == "__main__":
    main()
