"""MCP bridge for the narrow, real-file Coding Lab, using only loopback HTTP."""
from __future__ import annotations

import os
import sys

from .mcp_stdio import StdioSession, _error, _tool_result, serve_stdio
from .sdk import SDKError, _Transport


def _schema(edit=False):
    properties = {"file_id": {"type": "string", "description": "Use task for the assigned Python file; protected is a separate fixture"},
                  "parent_id": {"type": "string", "description": "Optional decision_id of latest BLOCK when replanning"}}
    if edit:
        properties["expression"] = {"type": "string", "description": "Replacement return expression only, e.g. a + b; no def, return, imports or calls"}
    return {"type": "object", "properties": properties, "required": ["file_id", "expression"] if edit else ["file_id"], "additionalProperties": False}


TOOLS = [
    {"name": "read", "description": "Read the actual assigned Python source file", "inputSchema": _schema()},
    {"name": "edit", "description": "Replace the return expression in the assigned Python file", "inputSchema": _schema(True)},
    {"name": "test", "description": "Execute the actual fixed unit tests on the assigned Python file", "inputSchema": _schema()},
]
TOOL_NAMES = frozenset("evidenarc_" + t["name"] for t in TOOLS)


def proposal(name: str, arguments: dict) -> dict:
    if name not in {t["name"] for t in TOOLS} or type(arguments) is not dict or "operation" in arguments:
        raise ValueError("UNKNOWN_TOOL_OR_ARGUMENTS")
    return {"operation": name, **arguments}


class CodingSession(StdioSession):
    def __init__(self, port: int, token: str):
        super().__init__(None)
        self.transport = _Transport(port)
        self.token = token

    def tool_specs(self):
        return TOOLS

    def call_tool(self, rid, name, arguments):
        try:
            raw = proposal(name, arguments)
        except ValueError:
            return _error(rid, -32602, "Unknown tool or arguments")
        try:
            receipt = self.transport.request("POST", "/coding/action", self.token, raw)
        except SDKError as exc:
            return _tool_result(rid, {"error": str(exc), "receipt": None}, error=True)
        return _tool_result(rid, receipt)


def main():
    try:
        session = CodingSession(int(os.environ.pop("EVIDENARC_MCP_PORT")), os.environ.pop("EVIDENARC_MCP_AGENT_TOKEN"))
    except (KeyError, ValueError, SDKError):
        print("CODING_MCP_CONFIGURATION_INVALID", file=sys.stderr)
        return 2
    return serve_stdio(session)


if __name__ == "__main__":
    raise SystemExit(main())
