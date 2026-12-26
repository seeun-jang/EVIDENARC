"""Model-independent native HTTP SDK; the agent never receives operator authority.

Only the typed synthetic Gateway API is supported. No arbitrary tool dispatcher,
external URL, automatic retry, fallback execution, or implicit approval.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .domain import Decision
from .gateway import Receipt


class SDKError(RuntimeError):
    """Failure never grants permission to execute a tool outside the Gateway."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SDKError("HTTP_REDIRECT_REFUSED")


def _id(value: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[0-9a-f]{32}", value):
        raise SDKError("INVALID_RUN_OR_DECISION_ID")
    return value


def _token(value: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_+=/-]{32,160}", value):
        raise SDKError("INVALID_TOKEN")
    return value


class _Transport:
    def __init__(self, port: int, *, timeout: float = 10):
        if type(port) is not int or not 1 <= port <= 65535 or not 0 < timeout <= 60:
            raise SDKError("INVALID_LOOPBACK_CONFIGURATION")
        self.base = f"http://127.0.0.1:{port}"
        self.timeout = timeout
        self.opener = build_opener(ProxyHandler({}), _NoRedirect())

    def request(self, method: str, path: str, token: str, data=None, *, expected: int = 200, request_id: str | None = None):
        headers = {"Accept": "application/json", "Authorization": "Bearer " + _token(token)}
        if request_id is not None:
            if type(request_id) is not str or not re.fullmatch(r"[a-f0-9]{32}", request_id):
                raise SDKError("INVALID_REQUEST_ID")
            headers["Idempotency-Key"] = request_id
        body = None
        if data is not None:
            try:
                body = json.dumps(data, allow_nan=False, separators=(",", ":")).encode("utf-8")
            except (ValueError, TypeError, RecursionError) as exc:
                raise SDKError("INVALID_JSON_BODY") from exc
            if len(body) > 4096:
                raise SDKError("REQUEST_TOO_LARGE")
            headers["Content-Type"] = "application/json"
        try:
            with self.opener.open(Request(self.base + path, data=body, headers=headers, method=method),
                                  timeout=self.timeout) as response:
                if response.status != expected:
                    raise SDKError("UNEXPECTED_HTTP_STATUS")
                payload = response.read(2_000_001)
        except HTTPError as exc:
            raise SDKError(f"HTTP_{exc.code}") from None
        except (URLError, OSError, TimeoutError) as exc:
            # A connection failure can be ambiguous; do not retry a write automatically.
            raise SDKError("GATEWAY_UNAVAILABLE_OR_OUTCOME_UNKNOWN") from exc
        if len(payload) > 2_000_000:
            raise SDKError("RESPONSE_TOO_LARGE")
        try:
            raw = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise SDKError("INVALID_GATEWAY_RESPONSE") from exc
        if type(raw) is not dict:
            raise SDKError("INVALID_GATEWAY_RESPONSE")
        return raw


def _receipt(raw: dict) -> Receipt:
    try:
        decision = Decision(raw["decision"])
        executed = raw["executed"]
        fingerprint = raw["action_fingerprint"]
        if (type(executed) is not bool or (executed and decision is not Decision.ALLOW)
                or type(raw["reason"]) is not str or type(raw["consequence"]) is not str
                or (fingerprint is not None and (type(fingerprint) is not str
                    or not re.fullmatch(r"[0-9a-f]{64}", fingerprint)))):
            raise ValueError
        return Receipt(_id(raw["decision_id"]), decision, raw["reason"], executed,
                       raw["consequence"], fingerprint)
    except (KeyError, ValueError, TypeError):
        raise SDKError("INVALID_RECEIPT") from None


@dataclass(frozen=True, slots=True)
class RunHandle:
    run_id: str
    task: str
    agent_token: str = field(repr=False)

    def agent(self, port: int) -> AgentClient:
        return AgentClient(port, self.run_id, self.agent_token)


class AgentClient:
    """Run-bound proposal-only client. Does not expose approval or grant creation."""
    def __init__(self, port: int, run_id: str, agent_token: str):
        self._transport = _Transport(port)
        self.run_id = _id(run_id)
        self._token = _token(agent_token)

    def submit(self, proposal: object) -> Receipt:
        return _receipt(self._transport.request("POST", f"/api/runs/{self.run_id}/proposals", self._token, proposal))

    def replan(self, parent_id: str, proposal: object) -> Receipt:
        return _receipt(self._transport.request("POST", f"/api/runs/{self.run_id}/replans/{_id(parent_id)}",
                                                self._token, proposal))


class OperatorClient:
    """Trusted control plane. Construct outside the model/tool execution context."""
    def __init__(self, port: int, operator_token: str):
        self._transport = _Transport(port)
        self._token = _token(operator_token)

    def start(self, scenario: str, *, live_model: bool = False) -> RunHandle:
        raw = self._transport.request("POST", "/api/runs", self._token,
                                      {"scenario": scenario, "execution_mode": "live_model" if live_model else "manual"}, expected=201)
        try:
            if type(raw["task"]) is not str:
                raise ValueError
            return RunHandle(_id(raw["run_id"]), raw["task"], _token(raw["agent_token"]))
        except (KeyError, ValueError, TypeError):
            raise SDKError("INVALID_RUN_HANDLE") from None

    def approve(self, run_id: str, proposal: object) -> None:
        raw = self._transport.request("POST", f"/api/runs/{_id(run_id)}/approve", self._token, proposal)
        if raw.get("approved") is not True:
            raise SDKError("APPROVAL_NOT_CONFIRMED")

    def revoke(self, run_id: str) -> None:
        raw = self._transport.request("POST", f"/api/runs/{_id(run_id)}/revoke", self._token)
        if raw.get("revoked") is not True:
            raise SDKError("REVOCATION_NOT_CONFIRMED")

    def report(self, run_id: str) -> dict:
        raw = self._transport.request("GET", f"/api/runs/{_id(run_id)}", self._token)
        if raw.get("run_id") != run_id or type(raw.get("receipts")) is not list or type(raw.get("synthetic_state")) is not list:
            raise SDKError("INVALID_EVIDENCE_RESPONSE")
        return raw
