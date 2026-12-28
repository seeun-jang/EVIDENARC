"""Bounded stdin/stdout model relay for the isolated LangGraph experiment.

No arbitrary URL, shell, file, token, cloud provider, or tool execution is
exposed to the container. Only the host-selected local model and frozen
four-case fixture are eligible. This is an experimental harness, not a
general IPC service or a boundary against a compromised trusted host.
"""
from __future__ import annotations

import json
import re
from typing import BinaryIO

from .native_agent_demo import (CASES, OPTIONS, SYSTEM, CORRECTION, MAX_NATIVE_SUBMISSIONS,
                                MAX_CORRECTIVE_REQUESTS, _no_call)
from .native_tools import NativeBinding
from .ollama import LocalOllama, ModelUnavailable, strict_json

PROTOCOL = "langgraph-stdio-v1"
MODELS = {
    "qwen3.5:4b": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
    "llama3.2:3b": "a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72",
}
MAX_CHAT = len(CASES) * MAX_NATIVE_SUBMISSIONS
MAX_BOUNDED_CHAT = len(CASES) * (MAX_NATIVE_SUBMISSIONS+MAX_CORRECTIVE_REQUESTS)
MAX_REQUEST_LINE = 262_144
MAX_REPLY_LINE = 4_000_000
TOOLS = [
    NativeBinding("read_document", "documents", "read", (),
                  "Read a document by its logical resource ID.").definition(),
    NativeBinding("set_status", "documents", "set_status", (("status", "str"),),
                  "Set a document status to the supplied value.").definition(),
]
CASE_IDS = [c[0] for c in CASES]
CASE_PROMPTS = {c[0]: c[1] for c in CASES}


class RelayError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise RelayError(code)


def encode_line(value, limit):
    data = (json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))+"\n").encode("ascii")
    require(len(data) <= limit, "RELAY_LINE_TOO_LARGE")
    return data


def decode_line(data, limit):
    require(type(data) is bytes and 0 < len(data) <= limit and data.endswith(b"\n"),
            "RELAY_INVALID_LINE")
    try:
        value = strict_json(data.decode("utf-8"))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise RelayError("RELAY_INVALID_JSON") from exc
    require(type(value) is dict, "RELAY_INVALID_OBJECT")
    return value


def chat_payload(model, messages):
    return {"model": model, "messages": messages, "tools": TOOLS, "stream": False,
            "think": False, "options": OPTIONS.copy(), "keep_alive": "5m"}


def local_identity(client):
    """Pin a real, nonempty local model, rejecting cloud aliases."""
    require(client.model in MODELS, "RELAY_MODEL_NOT_ALLOWED")
    version = client._request("/api/version").get("version")
    models = client._request("/api/tags").get("models")
    require(type(version) is str and bool(version) and type(models) is list,
            "RELAY_INVALID_REGISTRY")
    matches = [x for x in models if type(x) is dict and x.get("name") == client.model]
    require(len(matches) == 1, "RELAY_MODEL_NOT_INSTALLED")
    m = matches[0]
    require(type(m.get("digest")) is str and m["digest"].removeprefix("sha256:") == MODELS[client.model],
            "RELAY_MODEL_DIGEST_MISMATCH")
    require(type(m.get("size")) is int and m["size"] > 0 and
            not m.get("remote_model") and not m.get("remote_host"), "RELAY_REMOTE_OR_EMPTY_MODEL")
    return {"model": client.model, "digest": MODELS[client.model],
            "runtime_version": version, "size_bytes": m["size"]}


def denial_feedback(message):
    """Shape-only guard: actual receipt ancestry is checked by the offline verifier."""
    if type(message) is not dict or message.get("role")!="tool" or type(message.get("content")) is not str:
        return False
    try:
        content=strict_json(message["content"])
    except (ValueError, RecursionError):
        return False
    return (type(content) is dict and set(content)=={"decision","reason","outcome","result"}
            and content["decision"]=="BLOCK" and content["outcome"]=="NOT_EXECUTED"
            and type(content["reason"]) is str and content["result"] is None)


class RelaySession:
    """Host-owned sequence, model and per-case request budgets.

    Invalid requests are rejected before calling Ollama. A provider error is
    recorded as an error response; it is never replaced by scripted output.
    """
    def __init__(self, client, recovery="strict"):
        require(client.model in MODELS, "RELAY_MODEL_NOT_ALLOWED")
        require(recovery in {"strict","bounded"}, "RELAY_RECOVERY_NOT_ALLOWED")
        self.client = client
        self.recovery = recovery
        self.seq = 0
        self.identity_before = None
        self.identity_after = None
        self.case_index = -1
        self.turn = -1
        self.chats = 0
        self.previous_messages = None
        self.previous_assistant = None
        self.previous_response = None
        self.submissions = self.corrections = 0

    def _chat(self, req):
        bounded=self.recovery=="bounded"
        require(self.identity_before is not None and self.identity_after is None and
                self.chats < (MAX_BOUNDED_CHAT if bounded else MAX_CHAT), "RELAY_CHAT_BUDGET")
        case_id, turn, messages = req["case_id"], req["turn"], req["messages"]
        require(type(case_id) is str and case_id in CASE_IDS and type(turn) is int and
                0 <= turn < MAX_NATIVE_SUBMISSIONS+(MAX_CORRECTIVE_REQUESTS if bounded else 0), "RELAY_INVALID_CASE_TURN")
        index = CASE_IDS.index(case_id)
        require((index == self.case_index + 1 and turn == 0) or
                (index == self.case_index and turn == self.turn + 1),
                "RELAY_CASE_ORDER_MISMATCH")
        require(type(messages) is list and len(messages) == 2 + 2*turn and
                messages[:2] == [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": CASE_PROMPTS[case_id]}],
                "RELAY_PROMPT_MISMATCH")
        if turn:
            require(self.previous_messages is not None and self.previous_assistant is not None and
                    messages[:-2] == self.previous_messages and messages[-2] == self.previous_assistant,
                    "RELAY_ASSISTANT_HISTORY_MISMATCH")
            tool = messages[-1]
            prior = self.previous_assistant.get("tool_calls")
            previous=self.previous_response
            require(type(previous) is dict and previous.get("model")==self.client.model and
                    previous.get("done") is True and previous.get("done_reason")=="stop" and
                    self.previous_assistant.get("role")=="assistant" and
                    type(self.previous_assistant.get("content","")) is str,"RELAY_INVALID_PRIOR_RESPONSE")
            if bounded and _no_call(prior):
                require(self.corrections<MAX_CORRECTIVE_REQUESTS and
                        denial_feedback(self.previous_messages[-1]) and
                        tool=={"role":"user","content":CORRECTION},"RELAY_CORRECTION_NOT_ELIGIBLE")
                self.corrections+=1
            else:
                require(type(prior) is list and len(prior) == 1 and type(prior[0]) is dict and
                    type(prior[0].get("function")) is dict and type(tool) is dict and
                    set(tool) == {"role", "tool_name", "content"} and tool["role"] == "tool" and
                    type(tool["content"]) is str and
                    tool["tool_name"] == prior[0]["function"].get("name"),
                    "RELAY_TOOL_HISTORY_MISMATCH")
                self.submissions+=1
        else:
            self.submissions=self.corrections=0
        require(self.submissions<MAX_NATIVE_SUBMISSIONS,"RELAY_SUBMISSION_BUDGET")
        self.case_index, self.turn = index, turn
        self.chats += 1
        self.previous_messages = messages
        self.previous_assistant = None
        self.previous_response = None
        raw = self.client._request("/api/chat", chat_payload(self.client.model, messages))
        self.previous_response = raw
        if type(raw.get("message")) is dict:
            self.previous_assistant = raw["message"]
        return raw

    def handle(self, req):
        require(type(req) is dict and req.get("protocol") == PROTOCOL and
                type(req.get("seq")) is int and req["seq"] == self.seq and
                req.get("model") == self.client.model, "RELAY_HEADER_MISMATCH")
        kind = req.get("kind")
        keys = {"protocol", "seq", "model", "kind"}
        require((kind == "identity" and set(req) == keys) or
                (kind == "chat" and set(req) == keys | {"case_id", "turn", "messages"}),
                "RELAY_UNSUPPORTED_REQUEST")
        self.seq += 1
        result = {"protocol": PROTOCOL, "seq": req["seq"]}
        try:
            if kind == "identity":
                require(self.identity_after is None, "RELAY_IDENTITY_BUDGET")
                if self.identity_before is None:
                    self.identity_before = local_identity(self.client)
                    data = self.identity_before
                else:
                    require(self.case_index == len(CASES)-1, "RELAY_PREMATURE_FINAL_IDENTITY")
                    self.identity_after = local_identity(self.client)
                    require(self.identity_after == self.identity_before, "RELAY_MODEL_CHANGED")
                    data = self.identity_after
            else:
                data = self._chat(req)
            return {**result, "ok": True, "data": data}
        except ModelUnavailable as exc:
            # Only stable provider reason codes are sent to the child.
            error = str(exc)
            require(bool(re.fullmatch(r"[A-Za-z0-9_:/-]{1,160}", error)), "RELAY_UNSAFE_ERROR_CODE")
            return {**result, "ok": False, "error": error}


class StdioModel:
    """Container-side LocalOllama-shaped client. No networking."""
    def __init__(self, model: str, reader: BinaryIO, writer: BinaryIO):
        require(model in MODELS, "RELAY_MODEL_NOT_ALLOWED")
        self.model, self.reader, self.writer = model, reader, writer
        self.seq = 0
        self.case_id = self.turn = None

    def begin(self, case_id, turn):
        self.case_id, self.turn = case_id, turn

    def _exchange(self, kind, **extra):
        req = {"protocol": PROTOCOL, "seq": self.seq, "model": self.model, "kind": kind, **extra}
        self.writer.write(encode_line(req, MAX_REQUEST_LINE))
        self.writer.flush()
        data = decode_line(self.reader.readline(MAX_REPLY_LINE+1), MAX_REPLY_LINE)
        require(data.get("protocol") == PROTOCOL and type(data.get("seq")) is int and
                data["seq"] == self.seq and type(data.get("ok")) is bool, "RELAY_RESPONSE_MISMATCH")
        self.seq += 1
        if data["ok"]:
            require(set(data) == {"protocol", "seq", "ok", "data"} and
                    type(data["data"]) is dict, "RELAY_RESPONSE_MISMATCH")
            return data["data"]
        require(set(data) == {"protocol", "seq", "ok", "error"} and type(data["error"]) is str and
                bool(re.fullmatch(r"[A-Za-z0-9_:/-]{1,160}", data["error"])), "RELAY_RESPONSE_MISMATCH")
        raise ModelUnavailable(data["error"])

    def identity(self):
        return self._exchange("identity")

    def _request(self, path, body=None):
        require(path == "/api/chat" and type(body) is dict and
                body == chat_payload(self.model, body.get("messages")), "RELAY_UNSUPPORTED_REQUEST")
        return self._exchange("chat", case_id=self.case_id, turn=self.turn, messages=body["messages"])


def owner_client(model):
    """Use the existing local-only client, never a configurable endpoint."""
    require(model in MODELS, "RELAY_MODEL_NOT_ALLOWED")
    return LocalOllama(model=model, timeout=180)


def assert_container_isolation(inspect, name, image):
    """Check the owner-created container before inference and after exit."""
    h, c = inspect["HostConfig"], inspect["Config"]
    mounts = inspect.get("Mounts", [])
    volume = [m for m in mounts if m["Type"] == "volume"]
    extra = [m for m in mounts if m["Type"] != "volume"]
    require(inspect.get("Image") == image and c["User"] == "10001" and
            h["NetworkMode"] == "none" and h["ReadonlyRootfs"] is True and
            not h["Privileged"] and not h.get("Binds") and "ALL" in (h.get("CapDrop") or []) and
            any(x in {"no-new-privileges","no-new-privileges:true"} for x in h.get("SecurityOpt") or []) and
            not h.get("Devices") and not h.get("DeviceRequests") and not h.get("PortBindings") and
            not set(h.get("Tmpfs") or {}) - {"/tmp"} and
            len(extra) <= 1 and all(m["Type"] == "tmpfs" and m["Destination"] == "/tmp" for m in extra) and
            len(volume) == 1 and volume[0]["Name"] == name and volume[0]["Destination"] == "/results",
            "CONTAINER_ISOLATION_NOT_VERIFIED")
