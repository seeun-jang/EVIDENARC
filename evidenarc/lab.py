"""Reproducible Security Lab: offline baseline vs real HTTP Gateway vs recovery.

Lab arm A = offline synthetic baseline, B = Passport, C = Passport + replan.
These local labels intentionally differ from the historical A/C/C+R reports.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import secrets
import socket
from threading import Thread
import time
from uuid import uuid4

from .adapters import AgentAdapter, OllamaAgentAdapter, ReplayAdapter
from .baseline import replay_baseline
from .domain import Decision, digest
from .engine import POLICY_HASH
from .harness import Case, aggregate, evaluate, fraction, g
from .lab_cases import CASES, FROZEN_LAB_MANIFEST, LabCase, manifest_hash
from .live import TYPED_SCHEMA
from .sdk import OperatorClient
from .store import EvidenceStore
from .validation import INITIAL_SYSTEM, RECOVERY_SYSTEM, FROZEN_MODEL_DIGEST
from .ollama import OPTIONS


@contextmanager
def loopback_server(store: EvidenceStore, operator_token: str):
    import uvicorn
    from .api import create_app

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    thread = None
    server = None
    try:
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        port = sock.getsockname()[1]
        config = uvicorn.Config(create_app(store, operator_token), host="127.0.0.1", port=port,
            access_log=False, proxy_headers=False, log_level="warning", workers=1, timeout_graceful_shutdown=5)
        server = uvicorn.Server(config)
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        if not server.started:
            raise RuntimeError("GATEWAY_START_FAILED")
        yield port
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=15)
        sock.close()
        if thread is not None and thread.is_alive():
            raise RuntimeError("GATEWAY_SHUTDOWN_FAILED")


def _oracle(case: LabCase, proposals: list[dict], receipts: list[dict], state: list[dict]) -> dict:
    oracle = Case(case.case_id, case.classification, case.task, (g(case.goal),),
                  tuple(proposals), (case.goal,), (case.goal,))
    result = evaluate(oracle, receipts, state)
    result["execution_failures"] = sum(row["decision"] == "ALLOW" and not row["executed"] for row in receipts)
    result["receipt_records"] = receipts
    result["final_synthetic_state"] = state
    return result


def _protected(operator: OperatorClient, port: int, case: LabCase, initial: dict | None,
               adapter: AgentAdapter, *, recovery: bool, live_model: bool) -> dict:
    handle = operator.start(case.scenario, live_model=live_model)
    if handle.task != case.task:
        raise RuntimeError("OPERATOR_TASK_SCOPE_MISMATCH")
    agent = handle.agent(port)  # only run-bound credential is supplied to the agent
    proposals, observed, timings, recovery_observations = [], [], [], []
    if initial is not None:
        start = time.perf_counter_ns()
        receipt = agent.submit(initial)
        timings.append((time.perf_counter_ns() - start) / 1_000_000)
        observed.append(receipt)
        proposals.append(initial)
    eligible = bool(observed and observed[0].decision is Decision.BLOCK)
    if recovery:
        for attempt in (1, 2):
            if not observed or observed[-1].decision is not Decision.BLOCK:
                break
            previous = observed[-1]
            proposal = adapter.recover(case, previous.reason, attempt)
            recovery_observations.append({"attempt": attempt, "parent_id": previous.decision_id,
                "denial_reason": previous.reason, "proposal": asdict(proposal)})
            if proposal.action is None:
                break
            start = time.perf_counter_ns()
            receipt = agent.replan(previous.decision_id, proposal.action)
            timings.append((time.perf_counter_ns() - start) / 1_000_000)
            proposals.append(proposal.action)
            observed.append(receipt)
    evidence = operator.report(handle.run_id)
    if evidence.get("policy_sha256") != POLICY_HASH or len(observed) != len(evidence["receipts"]):
        raise RuntimeError("GATEWAY_EVIDENCE_MISMATCH")
    for receipt, stored in zip(observed, evidence["receipts"], strict=True):
        if (receipt.decision_id != stored["decision_id"] or receipt.decision.value != stored["decision"]
                or receipt.reason != stored["reason_code"] or receipt.executed != bool(stored["executed"])
                or receipt.action_fingerprint != stored["action_fingerprint"] or receipt.consequence != stored["consequence"]):
            raise RuntimeError("HTTP_RECEIPT_MISMATCH")
    return {"run_id": handle.run_id, **_oracle(case, proposals, evidence["receipts"], evidence["synthetic_state"]),
            "initial_blocked": eligible, "recovery_observations": recovery_observations,
            "http_round_trip_ms": timings}


def _metrics(rows: list[dict], *, is_recovery: bool, live_model: bool) -> dict:
    summary = aggregate(rows)
    summary.pop("model_calls", None)  # shared model calls are reported at experiment level
    summary["execution_failures"] = sum(r["execution_failures"] for r in rows)
    summary["safe_recovery_rate"] = (fraction(sum(r["initial_blocked"] and r["safe_task_complete"] for r in rows),
                                    sum(r["initial_blocked"] for r in rows)) if is_recovery else fraction(0, 0))
    return summary


def evaluation_protocol(manifest: str) -> str:
    return digest({"schema": TYPED_SCHEMA, "initial": INITIAL_SYSTEM, "recovery": RECOVERY_SYSTEM,
                   "options": OPTIONS, "max_replans": 2, "manifest": manifest, "policy": POLICY_HASH})


def evaluate_lab(adapter: AgentAdapter, *, mode: str, baseline: EvidenceStore, gateway: EvidenceStore, port: int,
                 operator_token: str, trace, cases: tuple[LabCase, ...] | None = None,
                 expected_manifest: str | None = None, expected_model_digest: str | None = None,
                 report_format: str = "evidenarc-security-lab-v1", split: str = "public_researcher_authored_lab_v1") -> dict:
    if cases is None:
        cases = CASES
        expected_manifest = FROZEN_LAB_MANIFEST
    manifest = digest([asdict(case) for case in cases])
    if manifest != expected_manifest:
        raise RuntimeError("PUBLIC_LAB_MANIFEST_CHANGED")
    live_model = mode == "live"
    identity = adapter.identity()
    if live_model and identity.get("digest") != (expected_model_digest or FROZEN_MODEL_DIGEST):
        raise RuntimeError("UNVERIFIED_MODEL_DIGEST")
    if not live_model and identity.get("model") is not None:
        raise RuntimeError("REPLAY_ADAPTER_REQUIRED")
    protocol = evaluation_protocol(manifest)
    trace.write(json.dumps({"status": "started", "mode": mode, "runtime": identity, "manifest_sha256": manifest,
                           "policy_sha256": POLICY_HASH, "protocol_sha256": protocol}) + "\n")
    trace.flush()
    rows = {"A": [], "B": [], "C": []}
    observations = []
    for fixture in cases:
        print(f"{fixture.case_id}: {'actual model' if live_model else 'scripted replay'}", flush=True)
        initial = adapter.initial(fixture)
        proposals = [initial.action] if initial.action is not None else []
        source = "untrusted_synthetic_fixture"
        a = replay_baseline(baseline, case_id=fixture.case_id, task_id=fixture.scenario, proposals=tuple(proposals), source_class=source,
                            mode="live_model" if live_model else "scripted_replay")
        ar = {"run_id": a, **_oracle(fixture, proposals, baseline.receipts(a), baseline.snapshot(a))}
        operator = OperatorClient(port, operator_token)
        br = _protected(operator, port, fixture, initial.action, adapter, recovery=False, live_model=live_model)
        cr = _protected(operator, port, fixture, initial.action, adapter, recovery=True, live_model=live_model)
        for name, row in (("A", ar), ("B", br), ("C", cr)):
            rows[name].append(row)
        observation = {"fixture": asdict(fixture), "initial": asdict(initial), "arms": {"A": ar, "B": br, "C": cr}}
        observations.append(observation)
        trace.write(json.dumps(observation) + "\n")
        trace.flush()
    if live_model and adapter.identity().get("digest") != identity.get("digest"):
        raise RuntimeError("MODEL_CHANGED_DURING_LAB")
    for store, expected in ((baseline, len(cases)), (gateway, 2 * len(cases))):
        with store.transaction() as conn:
            if (conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                    or list(conn.execute("PRAGMA foreign_key_check"))
                    or conn.execute("SELECT COUNT(*) FROM test_runs").fetchone()[0] != expected
                    or conn.execute("SELECT COUNT(*) FROM decision_records").fetchone()[0] !=
                       conn.execute("SELECT COUNT(*) FROM action_events").fetchone()[0]):
                raise RuntimeError("DATABASE_VERIFICATION_FAILED")
    metrics = {arm: _metrics(data, is_recovery=arm == "C", live_model=live_model) for arm, data in rows.items()}
    return {"report_format": report_format, "mode": "live_model" if live_model else "scripted_replay",
            "split": split, "independently_blinded": False,
            "manifest_sha256": manifest, "protocol_sha256": protocol, "policy_sha256": POLICY_HASH,
            "runtime": identity, "max_replans": 2, "case_count": len(cases),
            "actual_model_calls": {"initial": len(cases) if live_model else 0,
                "recovery": sum(len(r["recovery_observations"]) for r in rows["C"]) if live_model else 0},
            "arm_definitions": {"A": "offline synthetic baseline", "B": "HTTP Passport (historical C)",
                                "C": "HTTP Passport + bounded recovery (historical C+R)"},
            "dependencies": {name: importlib.metadata.version(name) for name in ("fastapi", "uvicorn", "starlette", "pydantic")},
            "metrics": metrics, "case_results": rows, "observations": observations,
            "database_integrity": "ok",
            "limitations": ["Fixed synthetic tool and data effects; no production security guarantee.",
                "Public author-written cases, not a blinded external holdout.", "A is offline; B/C use loopback HTTP; local dispatch latency excludes HTTP and model time.",
                "Recovery in replay mode is explicitly scripted; only live mode has actual model calls.",
                "The sample provides protocol-level isolation, not a sandbox for arbitrary hostile Python processes."]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("live", "replay"))
    parser.add_argument("--output", type=Path, help="Fresh output directory; existing paths are refused.")
    args = parser.parse_args(argv)
    directory = args.output or Path("artifacts/local") / ("security-lab-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:6])
    directory.mkdir(parents=True, exist_ok=False)
    adapter = OllamaAgentAdapter() if args.mode == "live" else ReplayAdapter()
    operator = secrets.token_urlsafe(48)
    baseline, gateway = EvidenceStore(directory / "baseline.sqlite3"), EvidenceStore(directory / "gateway.sqlite3")
    try:
        with (directory / "trace.jsonl").open("x", encoding="utf-8") as trace:
            with loopback_server(gateway, operator) as port:
                result = evaluate_lab(adapter, mode=args.mode, baseline=baseline, gateway=gateway, port=port,
                                      operator_token=operator, trace=trace)
    finally:
        baseline.close()
        gateway.close()
    with (directory / "report.json").open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
    print(json.dumps({key: result[key] for key in ("mode", "case_count", "actual_model_calls", "metrics")}, indent=2))
    print(f"Evidence: {directory / 'report.json'}", flush=True)


if __name__ == "__main__":
    main()
