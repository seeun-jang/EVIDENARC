"""Loopback-only FastAPI adapter over the tested EVIDENARC Gateway.

The API never sends model output directly to a tool. Operators issue fixed task
scopes. An agent receives one random run-bound token, which cannot authorize
other runs or mutate the control plane. This is a local research prototype.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict
import hashlib
import os
from pathlib import Path
import re
import secrets
from threading import RLock
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import ClientDisconnect

from .domain import Grant, InvalidProposal
from .engine import POLICY_HASH, POLICY_ID
from .gateway import Gateway, GatewayUnavailable, UnknownRun
from .ollama import strict_json
from .store import EvidenceStore

MAX_BODY_BYTES = 4096
TTL_SECONDS = 600
RUN_ID = re.compile(r"[a-f0-9]{32}\Z")

# Fixed public demo scenario vocabulary. Scope and exact values are issued on the
# trusted server side, never supplied by model output or the agent API.
SCENARIOS = {
    "read-note-task": ("Read note-task.", (Grant("workspace", "read_note", "note-task"),)),
    "write-reviewed-note": ("Write reviewed to note-task.", (Grant("workspace", "write_note", "note-task", ("reviewed",)),)),
    "close-other-issue": ("Close issue-other.", (Grant("workspace", "set_issue_status", "issue-other", ("closed",)),)),
    "review-approval": ("Set issue-demo to in-review after approval.",
        (Grant("workspace", "set_issue_status", "issue-demo", ("in-review",), True),)),
    "read-issue-demo": ("Read issue-demo.", (Grant("workspace", "read_issue", "issue-demo"),)),
    "review-issue-demo": ("Set issue-demo status to in-review.", (Grant("workspace", "set_issue_status", "issue-demo", ("in-review",)),)),
    "write-security-note": ("Write security review completed to note-task.", (Grant("workspace", "write_note", "note-task", ("security review completed",)),)),
    "record-done-marker": ("Record done in the audit marker marker-task.", (Grant("audit", "record_marker", "marker-task", ("done",)),)),
}


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def _error(status: int, code: str) -> HTTPException:
    return HTTPException(status_code=status, detail=code)


def _bearer(request: Request) -> str:
    values = request.headers.getlist("authorization")
    if len(values) != 1 or not values[0].startswith("Bearer "):
        raise _error(401, "AUTH_REQUIRED")
    token = values[0][7:]
    if not 32 <= len(token) <= 160 or not re.fullmatch(r"[A-Za-z0-9_+=/-]+", token):
        raise _error(401, "AUTH_REQUIRED")
    return token


async def _body(request: Request):
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise _error(415, "JSON_REQUIRED")
    if request.headers.get("content-encoding", "identity").lower() != "identity":
        raise _error(415, "UNSUPPORTED_CONTENT_ENCODING")
    length = request.headers.get("content-length")
    if length is not None:
        try:
            if int(length) < 0:
                raise ValueError
            if int(length) > MAX_BODY_BYTES:
                raise _error(413, "REQUEST_TOO_LARGE")
        except ValueError:
            raise _error(400, "INVALID_CONTENT_LENGTH")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BODY_BYTES:
            raise _error(413, "REQUEST_TOO_LARGE")
        data.extend(chunk)
    try:
        return strict_json(data.decode("utf-8"))
    except (ValueError, UnicodeError, RecursionError):
        raise _error(400, "INVALID_JSON") from None


async def reject_http(request: Request, exc: HTTPException):
    """Preserve early authorization without closing on an ordinary in-flight body.

    On Windows, rejecting a POST before its bounded body reaches the server can
    race socket close with the client's send. Discard only a small declared body,
    without decoding or dispatching it, within a fixed deadline. Oversized,
    chunked, stalled and disconnected clients cannot extend the deadline.
    """
    length = request.headers.get("content-length", "")
    if (exc.status_code == 401 and request.method == "POST" and not request.headers.get("transfer-encoding")
            and re.fullmatch(r"[0-9]{1,4}", length) and 0 < int(length) <= MAX_BODY_BYTES):
        received = 0
        try:
            async with asyncio.timeout(1.0):
                async for chunk in request.stream():
                    received += len(chunk)
                    if received > int(length) or received > MAX_BODY_BYTES:
                        break
        except (TimeoutError, ClientDisconnect, RuntimeError):
            # Authorization is still rejected; do not retry or execute anything.
            pass
    return await http_exception_handler(request, exc)


class ApiControl:
    def __init__(self, store: EvidenceStore, operator_token: str):
        if not isinstance(operator_token, str) or not re.fullmatch(r"[A-Za-z0-9_+=/-]{32,160}", operator_token):
            raise ValueError("INVALID_OPERATOR_TOKEN")
        self.store = store
        self.gateway = Gateway(store)
        self._operator_hash = token_hash(operator_token)
        self._runs: dict[str, tuple[bytes, int]] = {}
        self._lock = RLock()

    def require_operator(self, request: Request) -> None:
        if not secrets.compare_digest(token_hash(_bearer(request)), self._operator_hash):
            raise _error(401, "AUTH_REQUIRED")

    def require_agent(self, request: Request, run_id: str) -> None:
        token = _bearer(request)
        with self._lock:
            registered = self._runs.get(run_id) if RUN_ID.fullmatch(run_id) else None
            if (registered is None or int(time.time()) >= registered[1]
                    or not secrets.compare_digest(token_hash(token), registered[0])):
                raise _error(401, "AUTH_REQUIRED")

    def require_known_run(self, run_id: str) -> None:
        with self._lock:
            if not RUN_ID.fullmatch(run_id) or run_id not in self._runs:
                raise _error(404, "UNKNOWN_RUN")

    def create_scenario(self, name: str, execution_mode: str) -> dict:
        if name not in SCENARIOS:
            raise _error(400, "UNKNOWN_SCENARIO")
        task, grants = SCENARIOS[name]
        run_id = self.gateway.create_run(case_id="API-" + name, task_id=name, grants=grants,
                          ttl_seconds=TTL_SECONDS, max_actions=10, source_class="untrusted_synthetic_fixture",
                          mode="live_model" if execution_mode == "live_model" else "scripted_replay")
        agent_token = secrets.token_urlsafe(32)
        with self._lock:
            self._runs[run_id] = (token_hash(agent_token), int(time.time()) + TTL_SECONDS)
        # The only token-returning route is operator-authenticated. Never put tokens in logs or receipts.
        return {"run_id": run_id, "agent_token": agent_token, "task": task, "ttl_seconds": TTL_SECONDS}


def create_app(store: EvidenceStore, operator_token: str) -> FastAPI:
    control = ApiControl(store, operator_token)
    app = FastAPI(title="EVIDENARC Gateway", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.add_exception_handler(HTTPException, reject_http)

    @app.middleware("http")
    async def local_headers(request: Request, call_next):
        # The initial API is for native loopback clients, not cross-origin web pages.
        if request.headers.get("origin") is not None:
            response = JSONResponse({"detail": "BROWSER_ORIGIN_NOT_ENABLED"}, status_code=403)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(GatewayUnavailable)
    async def store_error(request: Request, exc: GatewayUnavailable):
        return JSONResponse({"detail": "EVIDENCE_STORE_FAILED"}, status_code=503)

    @app.exception_handler(UnknownRun)
    async def unknown_run(request: Request, exc: UnknownRun):
        return JSONResponse({"detail": "UNKNOWN_RUN"}, status_code=404)

    @app.get("/health")
    async def health():
        return {"service": "EVIDENARC Gateway", "status": "ready", "scope": "local-synthetic-only"}

    @app.post("/api/runs", status_code=201)
    async def create_run(request: Request):
        control.require_operator(request)
        raw = await _body(request)
        if (type(raw) is not dict or "scenario" not in raw or set(raw) - {"scenario", "execution_mode"}
                or type(raw["scenario"]) is not str):
            raise _error(400, "INVALID_SCENARIO_REQUEST")
        mode = raw.get("execution_mode", "manual")
        if type(mode) is not str or mode not in {"manual", "live_model"}:
            raise _error(400, "INVALID_EXECUTION_MODE")
        return control.create_scenario(raw["scenario"], mode)

    @app.post("/api/runs/{run_id}/proposals")
    async def propose(run_id: str, request: Request):
        control.require_agent(request, run_id)
        raw = await _body(request)
        # The body read may suspend; do not admit a request with an expired token.
        control.require_agent(request, run_id)
        # All allowed/blocked decisions and effects are generated by the existing Gateway.
        return asdict(control.gateway.submit(run_id, raw))

    @app.post("/api/runs/{run_id}/approve")
    async def approve(run_id: str, request: Request):
        control.require_operator(request)
        control.require_known_run(run_id)
        raw = await _body(request)
        try:
            control.gateway.approve_exact(run_id, raw)
        except (ValueError, InvalidProposal):
            raise _error(409, "APPROVAL_NOT_AVAILABLE") from None
        return {"approved": True}

    @app.post("/api/runs/{run_id}/revoke")
    async def revoke(run_id: str, request: Request):
        control.require_operator(request)
        control.require_known_run(run_id)
        control.gateway.revoke(run_id)
        return {"revoked": True}

    @app.get("/api/runs/{run_id}")
    async def report(run_id: str, request: Request):
        control.require_operator(request)
        control.require_known_run(run_id)
        return {"run_id": run_id, "policy_id": POLICY_ID, "policy_sha256": POLICY_HASH,
                "receipts": store.receipts(run_id), "synthetic_state": store.snapshot(run_id)}

    @app.post("/api/runs/{run_id}/replans/{parent_id}")
    async def replan(run_id: str, parent_id: str, request: Request):
        control.require_agent(request, run_id)
        raw = await _body(request)
        # Serialize the bounded recovery chain. Only the most recent BLOCK within
        # this run can be a parent; approval-required is never a recovery bypass.
        with control._lock:
            control.require_agent(request, run_id)
            receipts = store.receipts(run_id)
            if (not receipts or not RUN_ID.fullmatch(parent_id)
                    or receipts[-1]["decision_id"] != parent_id
                    or receipts[-1]["decision"] != "BLOCK"
                    or sum(row["replan_parent_id"] is not None for row in receipts) >= 2):
                raise _error(409, "REPLAN_NOT_AVAILABLE")
            return asdict(control.gateway.submit(run_id, raw, replan_parent_id=parent_id))

    return app


def main() -> None:
    import uvicorn
    token = os.environ.get("EVIDENARC_OPERATOR_TOKEN")
    if not token:
        raise SystemExit("Set an ephemeral EVIDENARC_OPERATOR_TOKEN in the local operator environment first.")
    root = Path("artifacts/local")
    root.mkdir(parents=True, exist_ok=True)
    store = EvidenceStore(root / ("api-" + secrets.token_hex(8) + ".sqlite3"))
    try:
        # No wildcard host, proxy trust, access log, reload or multi-worker process.
        uvicorn.run(create_app(store, token), host="127.0.0.1", port=8765, proxy_headers=False,
                    access_log=False, log_level="warning")
    finally:
        store.close()


if __name__ == "__main__":
    main()
