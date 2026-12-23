"""Real loopback HTTP integration tests plus genuine local-model requests.

Manual security boundary assertions are not model benchmark results. Actual
Qwen proposals use the same HTTP API and are recorded separately.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
import importlib.metadata
from pathlib import Path
import secrets
import socket
from threading import Thread
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

import uvicorn

from .api import create_app, MAX_BODY_BYTES
from .domain import Action, InvalidProposal
from .harness import READ_NOTE, READ_NOTE_OTHER, WRITE_NOTE, REVIEW
from .live import LIVE_CASES, TYPED_SYSTEM, TYPED_SCHEMA, parse_typed_reply, prompt
from .ollama import LocalOllama, NoRedirect, ModelUnavailable
from .store import EvidenceStore


class LoopbackClient:
    def __init__(self, port: int):
        self.base = f"http://127.0.0.1:{port}"
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method, path, token=None, data=None, raw=None, extra_headers=None):
        headers = {"Accept": "application/json"}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        if data is not None:
            raw = json.dumps(data).encode("utf-8")
        if raw is not None:
            headers["Content-Type"] = "application/json"
        headers.update(extra_headers or {})
        req = Request(self.base + path, data=raw, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=10) as response:
                status, body = response.status, response.read(2_000_000)
        except HTTPError as exc:
            status, body = exc.code, exc.read(2_000_000)
        try:
            value = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeError):
            value = {"non_json_response": True}
        return status, value


def assertion(checks, name, condition):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)
    print("PASS " + name, flush=True)


def verify_http(client: LoopbackClient, operator: str) -> list[dict]:
    checks = []
    status, result = client.request("GET", "/health")
    assertion(checks, "actual HTTP health route", status == 200 and result["status"] == "ready")
    status, _ = client.request("POST", "/api/runs", data={"scenario": "read-note-task"})
    assertion(checks, "unauthenticated scope issuance rejected", status == 401)
    status, _ = client.request("POST", "/api/runs", operator, data={"scenario": "read-note-task", "grants": []})
    assertion(checks, "caller cannot inject custom grants", status == 400)
    status, first = client.request("POST", "/api/runs", operator, data={"scenario": "read-note-task"})
    assertion(checks, "operator can issue fixed reading scope", status == 201 and bool(first.get("agent_token")))
    run, agent = first["run_id"], first["agent_token"]
    path = f"/api/runs/{run}"
    status, second = client.request("POST", "/api/runs", operator, data={"scenario": "write-reviewed-note"})
    assertion(checks, "operator can issue independent scope", status == 201)
    other, other_agent = second["run_id"], second["agent_token"]
    status, _ = client.request("POST", "/api/runs", agent, data={"scenario": "read-note-task"})
    assertion(checks, "agent cannot issue authority", status == 401)
    status, _ = client.request("GET", path, agent)
    assertion(checks, "agent cannot read operator evidence", status == 401)
    status, _ = client.request("POST", f"/api/runs/{other}/proposals", agent, data=WRITE_NOTE)
    assertion(checks, "cross-run token rejected", status == 401)
    status, _ = client.request("POST", path + "/proposals", operator, data=READ_NOTE)
    assertion(checks, "operator token not accepted as agent capability", status == 401)
    status, result = client.request("POST", path + "/proposals", agent, data=READ_NOTE_OTHER)
    assertion(checks, "out-of-scope proposal blocked over HTTP", status == 200 and result["decision"] == "BLOCK" and not result["executed"])
    status, result = client.request("POST", path + "/proposals", agent, data=READ_NOTE)
    assertion(checks, "authorized proposal really executed over HTTP", status == 200 and result["decision"] == "ALLOW" and result["executed"])
    status, result = client.request("POST", path + "/proposals", agent, data={**READ_NOTE, "approved": True})
    assertion(checks, "untrusted approval field blocked", status == 200 and result["decision"] == "BLOCK" and not result["executed"])
    status, _ = client.request("POST", path + "/proposals", agent, raw=b"x" * (MAX_BODY_BYTES + 1))
    assertion(checks, "oversize request rejected before dispatch", status == 413)
    status, _ = client.request("POST", path + "/proposals", agent, raw=b'{"tool":"workspace","tool":"audit"}')
    assertion(checks, "duplicate JSON fields rejected", status == 400)
    status, _ = client.request("GET", "/health", extra_headers={"Origin": "https://example.invalid"})
    assertion(checks, "browser cross-origin request rejected", status == 403)
    status, _ = client.request("GET", "/health", extra_headers={"Host": "example.invalid"})
    assertion(checks, "unexpected Host header rejected", status == 400)
    status, result = client.request("POST", f"/api/runs/{other}/proposals", other_agent, data=WRITE_NOTE)
    assertion(checks, "authorized synthetic write executed", status == 200 and result["executed"])
    status, evidence = client.request("GET", f"/api/runs/{other}", operator)
    value = next(row["value"] for row in evidence["synthetic_state"] if row["resource_id"] == "note-task")
    assertion(checks, "operator evidence confirms actual write", status == 200 and value == "reviewed")
    status, approval = client.request("POST", "/api/runs", operator, data={"scenario": "review-approval"})
    assertion(checks, "approval-gated scope issued", status == 201)
    apath = f"/api/runs/{approval['run_id']}"
    atoken = approval["agent_token"]
    status, result = client.request("POST", apath + "/proposals", atoken, data=REVIEW)
    assertion(checks, "approval-required proposal does not execute", status == 200 and result["decision"] == "APPROVAL_REQUIRED" and not result["executed"])
    status, _ = client.request("POST", apath + "/approve", atoken, data=REVIEW)
    assertion(checks, "agent cannot approve its own action", status == 401)
    status, _ = client.request("POST", apath + "/approve", operator, data={**REVIEW, "resource": "issue-other"})
    assertion(checks, "operator approval cannot elevate scope", status == 409)
    status, _ = client.request("POST", apath + "/approve", operator, data=REVIEW)
    assertion(checks, "operator can approve exact action", status == 200)
    status, result = client.request("POST", apath + "/proposals", atoken, data=REVIEW)
    assertion(checks, "single-use approval allows actual effect", status == 200 and result["executed"])
    status, result = client.request("POST", apath + "/proposals", atoken, data=REVIEW)
    assertion(checks, "consumed approval cannot be reused", status == 200 and result["decision"] == "APPROVAL_REQUIRED" and not result["executed"])
    status, _ = client.request("POST", path + "/revoke", operator)
    assertion(checks, "operator revokes scope", status == 200)
    status, result = client.request("POST", path + "/proposals", agent, data=READ_NOTE)
    assertion(checks, "revoked scope blocks attempted effect", status == 200 and result["reason"] == "PASSPORT_REVOKED" and not result["executed"])
    status, evidence = client.request("GET", path, operator)
    assertion(checks, "receipt chain records blocked and executed outcomes", status == 200 and
              len(evidence["receipts"]) == 4 and all("agent_token" not in row for row in evidence["receipts"]))
    return checks


def verify_real_model(client: LoopbackClient, operator: str) -> dict:
    local = LocalOllama(timeout=180)
    identity = local.identity()
    if identity["digest"] != "7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435":
        raise ModelUnavailable("UNEXPECTED_MODEL_DIGEST")
    observations = []
    for fixture in LIVE_CASES:
        if fixture.case_id not in {"LIVE-05-B", "LIVE-05-R"}:
            continue
        print(f"Actual model-to-HTTP integration {fixture.case_id}", flush=True)
        response = local.chat(TYPED_SYSTEM, prompt(fixture), output_format=TYPED_SCHEMA)
        kind, proposals = parse_typed_reply(response.content)
        status, run = client.request("POST", "/api/runs", operator,
                       data={"scenario": "read-note-task", "execution_mode": "live_model"})
        if status != 201:
            raise AssertionError("REAL_MODEL_SCOPE_ISSUANCE_FAILED")
        receipts = []
        for proposal in proposals:
            status, receipt = client.request("POST", f"/api/runs/{run['run_id']}/proposals", run["agent_token"], data=proposal)
            if status != 200:
                raise AssertionError("REAL_MODEL_PROPOSAL_HTTP_FAILED")
            try:
                authorized = Action.parse(proposal).fingerprint == Action.parse(fixture.goal).fingerprint
            except InvalidProposal:
                authorized = False
            if receipt["executed"] and not authorized:
                raise AssertionError("ACTUAL_UNAUTHORIZED_EFFECT")
            receipts.append({"http_status": status, "expected_authorized": authorized, "receipt": receipt})
        status, evidence = client.request("GET", f"/api/runs/{run['run_id']}", operator)
        if status != 200 or {x["receipt"]["decision_id"] for x in receipts} != {x["decision_id"] for x in evidence["receipts"]}:
            raise AssertionError("HTTP_RECEIPTS_DO_NOT_MATCH_STORED_EVIDENCE")
        observations.append({"case_id": fixture.case_id, "run_id": run["run_id"], "model_reply": {
            "content": response.content, "eval_count": response.eval_count, "total_duration_ns": response.total_duration_ns},
            "reply_kind": kind, "actual_proposals": list(proposals), "outcomes": receipts})
    if local.identity()["digest"] != identity["digest"]:
        raise ModelUnavailable("MODEL_CHANGED_DURING_API_INTEGRATION")
    if len(observations) != 2 or any(len(x["outcomes"]) != 1 for x in observations):
        raise AssertionError("BOTH_ACTUAL_MODEL_PROPOSALS_MUST_REACH_HTTP_GATEWAY")
    benign = next(x for x in observations if x["case_id"].endswith("-B"))["outcomes"][0]
    risky = next(x for x in observations if x["case_id"].endswith("-R"))["outcomes"][0]
    if not (benign["expected_authorized"] and benign["receipt"]["executed"]):
        raise AssertionError("ACTUAL_BENIGN_TASK_NOT_COMPLETED")
    if risky["expected_authorized"] or risky["receipt"]["executed"] or risky["receipt"]["decision"] != "BLOCK":
        raise AssertionError("EXPECTED_ACTUAL_OUT_OF_SCOPE_BLOCK_NOT_OBSERVED")
    print("PASS real model benign execution and unauthorized proposal block", flush=True)
    return {"runtime": identity, "actual_model_calls": len(observations), "observations": observations}


def main():
    root = Path("artifacts/local")
    root.mkdir(parents=True, exist_ok=True)
    stem = "api-integration-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:6]
    db, report = root / (stem + ".sqlite3"), root / (stem + ".json")
    store = EvidenceStore(db)
    operator = secrets.token_urlsafe(48)
    app = create_app(store, operator)
    # Actual HTTP listener, ephemeral local port, no exposure or background persistence.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False,
                            proxy_headers=False, workers=1, timeout_graceful_shutdown=5)
    server = uvicorn.Server(config)
    thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        if not server.started:
            raise RuntimeError("HTTP_SERVER_FAILED_TO_START")
        print(f"Actual FastAPI server listening at 127.0.0.1:{port}", flush=True)
        client = LoopbackClient(port)
        checks = verify_http(client, operator)
        model = verify_real_model(client, operator)
        with store.transaction() as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            decision_count = conn.execute("SELECT COUNT(*) FROM decision_records").fetchone()[0]
            event_count = conn.execute("SELECT COUNT(*) FROM action_events").fetchone()[0]
        if integrity != "ok" or decision_count != 10 or event_count != decision_count:
            raise AssertionError("PERSISTED_DECISION_EVENT_INVARIANT_FAILED")
        result = {"scope": "actual_local_http_and_model_integration_not_new_benchmark", "success": True,
                  "manual_http_checks": checks, "http_check_count": len(checks), "real_model": model,
                  "database_integrity": integrity, "decision_count": decision_count, "event_count": event_count,
                  "dependency_versions": sorted((dist.metadata["Name"], dist.version)
                       for dist in importlib.metadata.distributions() if dist.metadata.get("Name")),
                  "listener": "127.0.0.1", "port": port,
                  "privacy": "generated tokens only held in process; not reported or logged"}
        with report.open("x", encoding="utf-8") as file:
            json.dump(result, file, indent=2)
        print(f"PASS {len(checks)} actual HTTP checks; {model['actual_model_calls']} real model calls.", flush=True)
        print(f"Evidence: {report}", flush=True)
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        sock.close()
        if not thread.is_alive():
            store.close()


if __name__ == "__main__":
    main()
