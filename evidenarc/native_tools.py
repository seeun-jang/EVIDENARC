"""Explicit, proposal-only mediation for native function-tool calls.

Host-owned bindings describe tools; model output never selects an executor or
creates authority. No provider SDK, credentials, dynamic imports or fallback.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from .ollama import strict_json
from .registered_tools import ToolSpec, ToolAgent, ToolReceipt, _request_id
from .registered_http import RegisteredHTTPAgent


class NativeCallError(ValueError):
    """Stable protocol rejection before the gateway (not a policy receipt)."""


@dataclass(frozen=True, slots=True)
class NativeBinding:
    name: str
    tool: str
    operation: str
    fields: tuple[tuple[str, str], ...]
    description: str

    @classmethod
    def from_spec(cls, name: str, spec: ToolSpec, description: str) -> NativeBinding:
        if type(spec) is not ToolSpec:
            raise ValueError("INVALID_NATIVE_BINDING")
        return cls(name, spec.tool, spec.operation, spec.fields, description)

    def __post_init__(self):
        if (type(self.name) is not str or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", self.name)
                or type(self.description) is not str or not 1 <= len(self.description) <= 512):
            raise ValueError("INVALID_NATIVE_BINDING")
        # Reuse the registered schema validator without retaining the callback.
        ToolSpec(self.tool, self.operation, self.fields, lambda *_: None)
        if any(name == "resource" for name, _ in self.fields):
            raise ValueError("RESERVED_NATIVE_FIELD")

    def definition(self) -> dict:
        kinds = {"str": "string", "int": "integer", "bool": "boolean"}
        props = {"resource": {"type": "string", "description": "Logical resource identifier"}}
        props.update({name: {"type": kinds[kind]} for name, kind in self.fields})
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                "parameters": {"type": "object", "properties": props, "required": list(props),
                               "additionalProperties": False}}}


class NativeToolRouter:
    """Convert one native call into one registered-tool proposal.

    The host supplies a stable 32-hex delivery ID and, if appropriate, the
    latest blocked receipt ID. Provider IDs are correlation metadata only.
    This API deliberately does not execute batches or automatically retry.
    """
    def __init__(self, agent: ToolAgent | RegisteredHTTPAgent, bindings: tuple[NativeBinding, ...]):
        if type(agent) not in {ToolAgent, RegisteredHTTPAgent} or type(bindings) is not tuple or not 1 <= len(bindings) <= 100:
            raise ValueError("INVALID_NATIVE_ROUTER")
        if any(type(b) is not NativeBinding for b in bindings):
            raise ValueError("INVALID_NATIVE_BINDING")
        self._bindings = {b.name: b for b in bindings}
        if len(self._bindings) != len(bindings):
            raise ValueError("DUPLICATE_NATIVE_NAME")
        self._agent = agent

    def definitions(self) -> list[dict]:
        return [b.definition() for b in self._bindings.values()]

    def proposal(self, call: object, *, dialect: str) -> dict:
        if type(call) is not dict or type(dialect) is not str:
            raise NativeCallError("INVALID_CALL_ENVELOPE")
        if dialect == "ollama":
            if set(call) not in ({"function"}, {"id", "function"}):
                raise NativeCallError("INVALID_CALL_ENVELOPE")
        elif dialect == "openai":
            if set(call) != {"id", "type", "function"} or call["type"] != "function":
                raise NativeCallError("INVALID_CALL_ENVELOPE")
        else:
            raise NativeCallError("UNSUPPORTED_NATIVE_DIALECT")
        # Native Ollama versions may return a provider correlation ID.
        # Validate its shape but never use it as an authorization or delivery ID.
        if "id" in call and (type(call["id"]) is not str or not 1 <= len(call["id"]) <= 256
                             or any(ord(c) < 32 for c in call["id"])):
            raise NativeCallError("INVALID_CALL_ENVELOPE")
        function = call["function"]
        if type(function) is not dict:
            raise NativeCallError("INVALID_CALL_ENVELOPE")
        fields = set(function)
        if dialect == "ollama" and fields == {"name", "arguments", "index"}:
            if type(function["index"]) is not int or not 0 <= function["index"] <= 100:
                raise NativeCallError("INVALID_CALL_ENVELOPE")
        elif fields != {"name", "arguments"}:
            raise NativeCallError("INVALID_CALL_ENVELOPE")
        name = function["name"]
        if type(name) is not str or name not in self._bindings:
            raise NativeCallError("UNKNOWN_NATIVE_TOOL")
        binding = self._bindings[name]
        args = function["arguments"]
        if dialect == "openai":
            if type(args) is not str or len(args) > 16384:
                raise NativeCallError("INVALID_NATIVE_ARGUMENTS")
            try:
                args = strict_json(args)
            except (ValueError, RecursionError):
                raise NativeCallError("INVALID_NATIVE_ARGUMENTS") from None
        if type(args) is not dict or set(args) != {"resource", *(field for field, _ in binding.fields)}:
            raise NativeCallError("INVALID_NATIVE_ARGUMENT_FIELDS")
        # Do not coerce, repair, infer or clamp arguments. Values (including
        # resource) are checked independently by the registered-tool gateway.
        return {"tool": binding.tool, "operation": binding.operation, "resource": args["resource"],
                "arguments": {field: args[field] for field, _ in binding.fields}}

    def invoke(self, call: object, *, dialect: str, request_id: str,
               parent_id: str | None = None) -> ToolReceipt:
        _request_id(request_id)
        proposal = self.proposal(call, dialect=dialect)
        if parent_id is None:
            return self._agent.submit(proposal, request_id=request_id)
        return self._agent.replan(parent_id, proposal, request_id=request_id)
