"""Optional loopback HTTP adapter for registered application tools.

Only the trusted Python host registers handlers, starts sessions and supplies
run-bound tokens. HTTP callers cannot register tools, create grants, approve
or revoke runs. This is not a public production identity or TLS service.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
import hashlib
import re
import secrets
import socket
from threading import RLock, Thread
import time
from uuid import uuid4

from .domain import Decision
from .registered_tools import RegisteredToolError, ToolAgent, ToolReceipt, _request_id
from .sdk import SDKError, _Transport, _id


@dataclass(frozen=True, slots=True)
class HTTPHandle:
    session_id: str
    token: str = field(repr=False)

    def agent(self, port: int) -> RegisteredHTTPAgent:
        return RegisteredHTTPAgent(port, self.session_id, self.token)


class HTTPSessions:
    """Trusted host-side binding table; only token hashes are retained here."""

    def __init__(self, *, clock=None):
        self._sessions = {}
        self._lock = RLock()
        self._clock = time.monotonic if clock is None else clock

    def bind(self, agent: ToolAgent, *, ttl_seconds: int = 600) -> HTTPHandle:
        if type(agent) is not ToolAgent or type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 3600:
            raise ValueError("INVALID_HTTP_BINDING")
        session_id, token = uuid4().hex, secrets.token_urlsafe(48)
        with self._lock:
            self._sessions[session_id] = (hashlib.sha256(token.encode()).digest(), self._clock() + ttl_seconds, agent)
        return HTTPHandle(session_id, token)

    def unbind(self, handle: HTTPHandle):
        with self._lock:
            self._sessions.pop(handle.session_id, None)

    def authenticate(self, session_id: str, token: str) -> ToolAgent | None:
        if not re.fullmatch(r"[a-f0-9]{32}", session_id):
            return None
        with self._lock:
            binding = self._sessions.get(session_id)
            if (binding is None or self._clock() >= binding[1]
                    or not secrets.compare_digest(hashlib.sha256(token.encode()).digest(), binding[0])):
                return None
            return binding[2]


def create_app(sessions: HTTPSessions):
    # Import optional dependencies only when using this adapter.
    from fastapi import FastAPI, HTTPException, Request
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from starlette.responses import JSONResponse
    from .api import _bearer, _body, _error, reject_http

    # FastAPI resolves endpoint annotations in the module namespace. Define the
    # routes with actual Request annotations rather than deferred local strings.
    app = FastAPI(title="EVIDENARC Registered Tools", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.add_exception_handler(HTTPException, reject_http)

    @app.middleware("http")
    async def local_only(request, call_next):
        if request.headers.get("origin") is not None or request.client is None or request.client.host != "127.0.0.1":
            return JSONResponse({"detail": "LOCAL_NATIVE_CLIENT_ONLY"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    async def dispatch(request, session_id, parent_id=None):
        token = _bearer(request)
        if sessions.authenticate(session_id, token) is None:
            raise _error(401, "AUTH_REQUIRED")
        raw = await _body(request)
        keys = request.headers.getlist("idempotency-key")
        if len(keys) > 1:
            raise _error(400, "INVALID_REQUEST_ID")
        try:
            request_id = _request_id(keys[0]) if keys else None
        except RegisteredToolError:
            raise _error(400, "INVALID_REQUEST_ID") from None
        # Reading a request body can suspend the coroutine. Revalidate the
        # binding at admission; a session revoked/expired during the read
        # cannot submit. Unbinding cannot cancel an already admitted callback.
        agent = sessions.authenticate(session_id, token)
        if agent is None:
            raise _error(401, "AUTH_REQUIRED")
        try:
            receipt = agent.submit(raw, request_id=request_id) if parent_id is None else agent.replan(parent_id, raw, request_id=request_id)
        except RegisteredToolError as exc:
            code = str(exc)
            if code == "PROPOSAL_BUDGET_EXHAUSTED":
                raise _error(429, code) from None
            if code in {"INVALID_PARENT", "REPLAN_NOT_AVAILABLE", "UNKNOWN_OR_INACTIVE_RUN", "REQUEST_ID_ALREADY_USED"}:
                raise _error(409, code) from None
            raise _error(503, "REGISTERED_GATEWAY_UNAVAILABLE_OR_OUTCOME_UNKNOWN") from None
        return {**asdict(receipt), "executed": receipt.executed}

    async def submit(request, session_id: str):
        return await dispatch(request, session_id)

    async def replan(request, session_id: str, parent_id: str):
        return await dispatch(request, session_id, parent_id)

    submit.__annotations__["request"] = Request
    replan.__annotations__["request"] = Request
    app.post("/registered/{session_id}/proposals")(submit)
    app.post("/registered/{session_id}/replans/{parent_id}")(replan)
    return app


class RegisteredHTTPAgent:
    """Remote proposal-only SDK with the same receipt and recovery contract."""

    def __init__(self, port: int, session_id: str, token: str):
        self._transport = _Transport(port)
        self._session_id, self._token = _id(session_id), token

    @staticmethod
    def _receipt(raw):
        try:
            decision = Decision(raw["decision"])
            outcome = raw["outcome"]
            if (outcome not in {"NOT_EXECUTED", "EXECUTED", "OUTCOME_UNKNOWN"}
                    or (outcome != "NOT_EXECUTED") != (decision == Decision.ALLOW)
                    or type(raw["reason"]) is not str
                    or (outcome != "EXECUTED" and raw["result"] is not None)
                    or (raw["error_code"] is not None and type(raw["error_code"]) is not str)):
                raise ValueError
            receipt = ToolReceipt(_id(raw["decision_id"]), decision, raw["reason"], outcome, raw["result"], raw["error_code"])
            if raw["executed"] is not receipt.executed:
                raise ValueError
            return receipt
        except (KeyError, ValueError, TypeError):
            raise SDKError("INVALID_REGISTERED_RECEIPT") from None

    def submit(self, proposal: object, *, request_id: str | None = None) -> ToolReceipt:
        return self._receipt(self._transport.request("POST", f"/registered/{self._session_id}/proposals", self._token, proposal, request_id=request_id))

    def replan(self, parent_id: str, proposal: object, *, request_id: str | None = None) -> ToolReceipt:
        return self._receipt(self._transport.request("POST", f"/registered/{self._session_id}/replans/{_id(parent_id)}", self._token, proposal, request_id=request_id))


@contextmanager
def serve_local(sessions: HTTPSessions):
    """Run one short-lived IPv4 loopback listener, no proxy/header trust or access logs."""
    import uvicorn

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server = thread = None
    try:
        sock.bind(("127.0.0.1", 0))
        sock.listen(64)
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(sessions), host="127.0.0.1", port=port,
            proxy_headers=False, access_log=False, log_level="warning", workers=1, timeout_graceful_shutdown=5))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        if not server.started:
            raise RegisteredToolError("REGISTERED_HTTP_START_FAILED")
        yield port
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=15)
        sock.close()
        if thread is not None and thread.is_alive():
            raise RegisteredToolError("REGISTERED_HTTP_SHUTDOWN_FAILED")
