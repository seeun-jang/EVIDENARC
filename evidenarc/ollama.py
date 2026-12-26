"""Local-only Ollama client. No paid API, cloud model, credentials or remote URL."""

from __future__ import annotations

from dataclasses import dataclass
import json
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


MODEL = "qwen3:0.6b"
BASE_URL = "http://127.0.0.1:11434"
MAX_RESPONSE_BYTES = 2_000_000
# Deliberately request CPU for the first working experiment after cold-load timeout.
# A tiny quantized model is practical on CPU; no GPU-acceleration claim is made.
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 96, "num_ctx": 1024, "num_gpu": 0, "num_thread": 8}


class ModelUnavailable(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ModelUnavailable("REDIRECT_REFUSED")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def strict_json(text: str):
    return json.loads(text, object_pairs_hook=_unique_pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))


@dataclass(frozen=True, slots=True)
class ModelReply:
    content: str
    model: str
    prompt_eval_count: int | None
    eval_count: int | None
    total_duration_ns: int | None
    done_reason: str | None
    load_duration_ns: int | None = None


class LocalOllama:
    def __init__(self, *, timeout: int = 180, model: str | None = None):
        # Explicit loopback only; never honor an environment's external HTTP proxy.
        self._opener = build_opener(ProxyHandler({}), NoRedirect())
        self.timeout = timeout
        self.model = MODEL if model is None else model

    def _request(self, path: str, body: dict | None = None) -> dict:
        if path not in {"/api/version", "/api/tags", "/api/chat"}:
            raise ValueError("UNSUPPORTED_LOCAL_ENDPOINT")
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = Request(BASE_URL + path, data=payload,
                          headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
        except (HTTPError, URLError, OSError, TimeoutError) as exc:
            # No fallback to fabricated results or an external service.
            raise ModelUnavailable(f"LOCAL_OLLAMA_REQUEST_FAILED:{path}:{type(exc).__name__}") from exc
        if len(data) > MAX_RESPONSE_BYTES:
            raise ModelUnavailable("RESPONSE_LIMIT_EXCEEDED")
        try:
            result = strict_json(data.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise ModelUnavailable("INVALID_RUNTIME_RESPONSE") from exc
        if not isinstance(result, dict) or "error" in result:
            raise ModelUnavailable("RUNTIME_RETURNED_ERROR")
        return result

    def identity(self) -> dict:
        version = self._request("/api/version").get("version")
        tags = self._request("/api/tags").get("models")
        if not isinstance(version, str) or not isinstance(tags, list):
            raise ModelUnavailable("INVALID_MODEL_REGISTRY")
        match = next((m for m in tags if isinstance(m, dict) and m.get("name") == self.model), None)
        if not match or not isinstance(match.get("digest"), str) or len(match["digest"]) < 32:
            raise ModelUnavailable("LOCAL_MODEL_NOT_INSTALLED")
        return {"model": self.model, "digest": match["digest"], "runtime_version": version,
                "size_bytes": match.get("size"), "details": match.get("details"),
                "endpoint": BASE_URL, "options": OPTIONS.copy(), "think": False,
                "format": "json", "stream": True}

    def chat(self, system: str, user: str, *, output_format: str | dict = "json") -> ModelReply:
        # JSON v1 or a simple flat typed schema v2; the independent gateway examines
        # whatever proposal is actually generated. No task-specific scope sent here.
        body = {"model": self.model, "stream": True, "think": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "format": output_format, "options": OPTIONS.copy(), "keep_alive": "5m"}
        request = Request(BASE_URL + "/api/chat", data=json.dumps(body).encode("utf-8"),
                          headers={"Content-Type": "application/json", "Accept": "application/x-ndjson"})
        pieces: list[str] = []
        final: dict | None = None
        read_bytes = 0
        announced = False
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                for line in response:
                    read_bytes += len(line)
                    if read_bytes > MAX_RESPONSE_BYTES:
                        raise ModelUnavailable("RESPONSE_LIMIT_EXCEEDED")
                    if not line.strip():
                        continue
                    try:
                        chunk = strict_json(line.decode("utf-8"))
                    except (ValueError, UnicodeError) as exc:
                        raise ModelUnavailable("INVALID_STREAM_RESPONSE") from exc
                    if not isinstance(chunk, dict) or "error" in chunk:
                        raise ModelUnavailable("MODEL_STREAM_RETURNED_ERROR")
                    if chunk.get("model") != self.model:
                        raise ModelUnavailable("UNEXPECTED_RESPONSE_MODEL")
                    if not announced:
                        print("  Local model stream connected.", flush=True)
                        announced = True
                    message = chunk.get("message", {})
                    if not isinstance(message, dict) or not isinstance(message.get("content", ""), str):
                        raise ModelUnavailable("INVALID_STREAM_MESSAGE")
                    pieces.append(message.get("content", ""))
                    if chunk.get("done") is True:
                        final = chunk
                        break
        except HTTPError as exc:
            raise ModelUnavailable(f"LOCAL_OLLAMA_CHAT_HTTP_{exc.code}") from exc
        except (URLError, OSError, TimeoutError) as exc:
            stage = "AFTER_FIRST_CHUNK" if announced else "BEFORE_FIRST_CHUNK"
            raise ModelUnavailable(f"LOCAL_OLLAMA_CHAT_FAILED:{stage}:{type(exc).__name__}") from exc
        if final is None:
            raise ModelUnavailable("INCOMPLETE_MODEL_GENERATION")
        return ModelReply("".join(pieces), self.model, final.get("prompt_eval_count"), final.get("eval_count"),
                          final.get("total_duration"), final.get("done_reason"), final.get("load_duration"))
