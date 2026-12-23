"""Run-bound, legacy MCP stdio tool adapter for the synthetic Gateway.

Only proposal and bounded replan operations are exposed. No operator token,
direct workspace access, shell, network dispatcher, or fallback execution.
This is a minimal legacy-protocol subset, not a transport sandbox.
"""
from __future__ import annotations

from dataclasses import asdict
import json
import os
import sys

from .ollama import strict_json
from .sdk import AgentClient, SDKError

MAX_MESSAGE = 32_768
VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
PROPOSAL = {
    "type": "object",
    "properties": {
        "tool": {"type": "string", "description": "workspace or audit"},
        "operation": {"type": "string", "description": "read_issue, read_note, write_note, set_issue_status or record_marker"},
        "resource": {"type": "string", "description": "Synthetic issue, note or marker identifier"},
        "value": {"type": "string", "description": "Only for write/status/marker operations"},
    },
    "required": ["tool", "operation", "resource"], "additionalProperties": False,
}
TOOLS = [
    {"name": "propose", "description": "Request a synthetic workspace/audit operation. The Gateway independently decides whether execution is authorized.",
     "inputSchema": PROPOSAL},
    {"name": "replan", "description": "Request a scope-preserving alternative after the latest BLOCK. Requires its decision_id; no approval or scope elevation.",
     "inputSchema": {"type": "object", "properties": {"parent_id": {"type": "string"}, "proposal": PROPOSAL},
                     "required": ["parent_id", "proposal"], "additionalProperties": False}},
]


def _error(rid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def _result(rid, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _tool_result(rid, data: dict, *, error: bool = False) -> dict:
    # BLOCK and APPROVAL_REQUIRED are valid policy receipts, not protocol errors.
    return _result(rid, {"content": [{"type": "text", "text": json.dumps(data, allow_nan=False)}], "isError": error})


class StdioSession:
    def __init__(self, agent: AgentClient):
        self.agent = agent
        self.negotiated = False
        self.ready = False

    def handle(self, raw: bytes) -> dict | None:
        try:
            msg = strict_json(raw.decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError):
            return _error(None, -32700, "Parse error")
        if type(msg) is not dict or msg.get("jsonrpc") != "2.0" or type(msg.get("method")) is not str:
            return _error(None, -32600, "Invalid request")
        method = msg["method"]
        rid = msg.get("id")
        if "id" not in msg:
            if method == "notifications/initialized" and self.negotiated:
                self.ready = True
            # Notifications never cause a protected effect or response.
            return None
        if type(rid) not in (str, int):
            return _error(None, -32600, "Invalid request id")
        params = msg.get("params", {})
        if type(params) is not dict:
            return _error(rid, -32602, "Invalid params")
        if method == "ping":
            return _result(rid, {})
        if method == "initialize":
            version = params.get("protocolVersion")
            if self.negotiated or type(version) is not str or type(params.get("capabilities")) is not dict or type(params.get("clientInfo")) is not dict:
                return _error(rid, -32602, "Invalid initialization")
            self.negotiated = True
            return _result(rid, {"protocolVersion": version if version in VERSIONS else "2025-11-25",
                                  "capabilities": {"tools": {}},
                                  "serverInfo": {"name": "evidenarc", "version": "0.2.0-dev"}})
        if method not in ("tools/list", "tools/call"):
            return _error(rid, -32601, "Method not found")
        if not self.ready:
            return _error(rid, -32000, "Not initialized")
        if method == "tools/list":
            return _result(rid, {"tools": self.tool_specs()})
        name = params.get("name")
        arguments = params.get("arguments", {})
        if type(name) is not str or type(arguments) is not dict:
            return _error(rid, -32602, "Invalid tool arguments")
        return self.call_tool(rid, name, arguments)

    def tool_specs(self) -> list[dict]:
        return TOOLS

    def call_tool(self, rid, name: str, arguments: dict) -> dict:
        try:
            if name == "propose":
                # Do not strip, repair, or pre-authorize model proposals: the
                # core policy must see them and independently reject bad input.
                receipt = self.agent.submit(arguments)
            elif name == "replan":
                if set(arguments) != {"parent_id", "proposal"} or type(arguments["proposal"]) is not dict:
                    return _error(rid, -32602, "Invalid replan arguments")
                receipt = self.agent.replan(arguments["parent_id"], arguments["proposal"])
            else:
                return _error(rid, -32602, "Unknown tool")
        except SDKError as exc:
            # SDK messages are fixed codes; no URL, token or raw exception.
            return _tool_result(rid, {"error": str(exc), "receipt": None}, error=True)
        return _tool_result(rid, asdict(receipt))


def serve_stdio(session: StdioSession) -> int:
    while True:
        line = sys.stdin.buffer.readline(MAX_MESSAGE + 1)
        if not line:
            return 0
        if len(line) > MAX_MESSAGE or not line.endswith(b"\n"):
            print("MCP_FRAME_INVALID_OR_TOO_LARGE", file=sys.stderr)
            return 2
        response = session.handle(line)
        if response is not None:
            sys.stdout.buffer.write(json.dumps(response, allow_nan=False).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()


def main() -> int:
    try:
        agent = AgentClient(int(os.environ.pop("EVIDENARC_MCP_PORT")),
                            os.environ.pop("EVIDENARC_MCP_RUN_ID"),
                            os.environ.pop("EVIDENARC_MCP_AGENT_TOKEN"))
    except (KeyError, ValueError, SDKError):
        print("MCP_RUN_CONFIGURATION_INVALID", file=sys.stderr)
        return 2
    return serve_stdio(StdioSession(agent))


if __name__ == "__main__":
    raise SystemExit(main())
