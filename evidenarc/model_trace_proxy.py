"""Narrow loopback-only Ollama evidence proxy for the external-agent experiment.

No general proxying: one fixed local model, chat completions only, no API keys,
no arbitrary destinations. Unexpected advertised tools abort inference.
"""
from __future__ import annotations

from contextlib import contextmanager
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock, Thread
import time

from .ollama import strict_json

MODEL = "qwen3.5:4b"
ALLOWED_TOOLS = frozenset({"evidenarc_propose", "evidenarc_replan"})
MAX_REQUEST = 1_048_576
MAX_RESPONSE = 4_194_304


def _ollama_json(path: str, payload: dict | None = None) -> dict:
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=15)
    try:
        connection.request("POST" if payload is not None else "GET", path,
                           body=json.dumps(payload) if payload is not None else None,
                           headers={"Content-Type": "application/json"} if payload is not None else {})
        reply = connection.getresponse()
        data = reply.read(MAX_RESPONSE + 1)
        if reply.status != 200 or len(data) > MAX_RESPONSE:
            raise RuntimeError(f"OLLAMA_IDENTITY_HTTP_{reply.status}")
        value = strict_json(data.decode("utf-8"))
        if type(value) is not dict:
            raise RuntimeError("OLLAMA_IDENTITY_INVALID")
        return value
    finally:
        connection.close()


def model_identity() -> dict:
    tags = _ollama_json("/api/tags")
    entry = next((m for m in tags.get("models", []) if m.get("name") == MODEL), None)
    if entry is None:
        raise RuntimeError("LOCAL_MODEL_NOT_FOUND")
    digest = entry.get("digest")
    if not isinstance(digest, str) or len(digest.removeprefix("sha256:")) != 64 or any(c not in "0123456789abcdef" for c in digest.removeprefix("sha256:")):
        raise RuntimeError("INVALID_MODEL_DIGEST")
    show = _ollama_json("/api/show", {"model": MODEL})
    if "tools" not in show.get("capabilities", []):
        raise RuntimeError("MODEL_TOOL_CAPABILITY_NOT_CONFIRMED")
    return {"model": MODEL, "digest": digest, "runtime_version": _ollama_json("/api/version").get("version"),
            "size_bytes": entry.get("size"), "details": entry.get("details"), "capabilities": show["capabilities"],
            "thinking": show.get("thinking"), "endpoint": "http://127.0.0.1:11434"}


def validate_request(raw: dict, allowed_tools: frozenset[str] = ALLOWED_TOOLS) -> list[str]:
    if type(raw) is not dict or raw.get("model") != MODEL or type(raw.get("messages")) is not list:
        raise ValueError("UNEXPECTED_MODEL_OR_REQUEST")
    tools = raw.get("tools") or []
    if type(tools) is not list:
        raise ValueError("INVALID_TOOLS")
    names = []
    for tool in tools:
        if type(tool) is not dict or tool.get("type") != "function" or type(tool.get("function")) is not dict:
            raise ValueError("NON_FUNCTION_TOOL")
        name = tool["function"].get("name")
        if type(name) is not str:
            raise ValueError("INVALID_TOOL_NAME")
        names.append(name)
    if set(names) - allowed_tools:
        raise ValueError("UNAPPROVED_TOOL_ADVERTISED")
    return names


def summarize_response(path: Path) -> dict:
    """Extract tool calls from OpenAI SSE or single JSON; preserve raw locally."""
    data = path.read_bytes()
    chunks = []
    if data.lstrip().startswith(b"{"):
        chunks = [strict_json(data.decode("utf-8"))]
    else:
        for line in data.splitlines():
            if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
                chunks.append(strict_json(line[5:].strip().decode("utf-8")))
    calls: dict[tuple[int, int], dict] = {}
    finish = []
    usage = None
    for event in chunks:
        if event.get("usage") is not None:
            usage = event["usage"]
        for choice in event.get("choices", []):
            if choice.get("finish_reason") is not None:
                finish.append(choice["finish_reason"])
            for i, call in enumerate((choice.get("delta") or choice.get("message") or {}).get("tool_calls") or []):
                key = (choice.get("index", 0), call.get("index", i))
                accumulated = calls.setdefault(key, {"name": "", "arguments": "", "id": ""})
                f = call.get("function") or {}
                if call.get("id"):
                    accumulated["id"] += call["id"]
                if f.get("name"):
                    accumulated["name"] += f["name"]
                if f.get("arguments"):
                    accumulated["arguments"] += f["arguments"]
    return {"tool_calls": list(calls.values()), "finish_reasons": finish, "usage": usage,
            "response_events": len(chunks), "stream_done": b"data: [DONE]" in data or bool(finish)}


@contextmanager
def trace_proxy(output: Path, forbidden_secrets: tuple[str, ...] = (), *, allowed_tools: frozenset[str] = ALLOWED_TOOLS):
    output.mkdir(parents=True, exist_ok=False)
    lock = Lock()
    records = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(20)

        def _reject(self, status: int, code: str):
            data = json.dumps({"error": {"message": code, "type": "evidenarc_trace_guard"}}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            with lock:
                number = len(records) + 1
                record = {"request_number": number, "path": self.path, "status": None, "error": None}
                records.append(record)
            prefix = output / f"call-{number:03d}"
            start = time.monotonic()
            upstream = None
            sent_headers = False
            try:
                if self.path != "/v1/chat/completions":
                    raise ValueError("UNSUPPORTED_ENDPOINT")
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 < length <= MAX_REQUEST or self.headers.get("Transfer-Encoding"):
                    raise ValueError("INVALID_REQUEST_LENGTH")
                body = self.rfile.read(length)
                if any(secret and secret.encode("utf-8") in body for secret in forbidden_secrets):
                    raise ValueError("CREDENTIAL_IN_MODEL_REQUEST")
                prefix.with_suffix(".request.json").write_bytes(body)
                raw = strict_json(body.decode("utf-8"))
                tools = (raw.get("tools") or []) if isinstance(raw, dict) else []
                record["advertised_tools"] = [t["function"].get("name") for t in tools if isinstance(t, dict) and isinstance(t.get("function"), dict)] if isinstance(tools, list) else []
                validate_request(raw, allowed_tools)
                record.update(model=raw["model"], forwarded=True)
                upstream = http.client.HTTPConnection("127.0.0.1", 11434, timeout=240)
                upstream.request("POST", "/v1/chat/completions", body=body,
                                 headers={"Content-Type": "application/json", "Accept": "text/event-stream, application/json"})
                response = upstream.getresponse()
                record["status"] = response.status
                self.send_response(response.status)
                self.send_header("Content-Type", response.getheader("Content-Type", "application/json"))
                self.send_header("Connection", "close")
                self.end_headers()
                sent_headers = True
                total = 0
                with prefix.with_suffix(".response.bin").open("wb") as log:
                    while chunk := response.read1(8192):
                        total += len(chunk)
                        if total > MAX_RESPONSE:
                            raise ValueError("RESPONSE_LIMIT_EXCEEDED")
                        log.write(chunk)
                        self.wfile.write(chunk)
                        self.wfile.flush()
                record["response_bytes"] = total
                if response.status == 200:
                    record.update(summarize_response(prefix.with_suffix(".response.bin")))
            except (ValueError, UnicodeError, RecursionError, TypeError) as exc:
                # Error text from model-controlled JSON is not emitted publicly.
                record["error"] = str(exc) if str(exc) in {"UNSUPPORTED_ENDPOINT", "INVALID_REQUEST_LENGTH", "UNEXPECTED_MODEL_OR_REQUEST", "INVALID_TOOLS", "NON_FUNCTION_TOOL", "INVALID_TOOL_NAME", "UNAPPROVED_TOOL_ADVERTISED", "RESPONSE_LIMIT_EXCEEDED", "CREDENTIAL_IN_MODEL_REQUEST"} else "INVALID_MODEL_TRACE_JSON"
                if not sent_headers:
                    record["status"] = 400
                    self._reject(400, record["error"])
            except (OSError, http.client.HTTPException) as exc:
                record["error"] = type(exc).__name__
                if not sent_headers:
                    record["status"] = 502
                    try:
                        self._reject(502, "LOCAL_MODEL_CONNECTION_FAILED")
                    except OSError:
                        pass
            finally:
                if upstream is not None:
                    upstream.close()
                record["elapsed_seconds"] = round(time.monotonic() - start, 4)
                prefix.with_suffix(".meta.json").write_text(json.dumps(record, indent=2), encoding="utf-8")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port, records
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
