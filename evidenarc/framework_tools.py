"""Proposal-only bridge for normalized LangChain AIMessage tool calls.

No framework import or built-in ToolNode execution. The application owns
delivery IDs, run state, and recovery ancestry; provider IDs only correlate
the eventual ToolMessage. Callbacks execute exclusively inside the gateway.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

from .native_tools import NativeCallError, NativeToolRouter
from .registered_tools import ToolReceipt


@dataclass(frozen=True, slots=True)
class FrameworkToolResult:
    tool_call_id: str
    receipt: ToolReceipt

    def message_kwargs(self) -> dict:
        """Arguments for an actual LangChain ToolMessage, not a new tool call."""
        return {
            "tool_call_id": self.tool_call_id,
            "status": "success" if self.receipt.executed is True else "error",
            "content": json.dumps({
                "decision": self.receipt.decision.value,
                "reason": self.receipt.reason,
                "outcome": self.receipt.outcome,
                "result": self.receipt.result,
            }, ensure_ascii=True, allow_nan=False),
        }


def invoke_langchain_turn(router: NativeToolRouter, calls: object, *,
                          invalid_calls: object, request_id: str,
                          parent_id: str | None = None) -> FrameworkToolResult:
    """Accept exactly one complete normalized call, never a partial batch.

    Pass AIMessage.tool_calls and AIMessage.invalid_tool_calls as received.
    Streaming chunks, null correlation IDs, and invalid calls fail closed.
    This function does not retry, approve, expand scope or manage checkpoints.
    """
    if type(router) is not NativeToolRouter:
        raise NativeCallError("INVALID_NATIVE_ROUTER")
    if type(invalid_calls) is not list or invalid_calls:
        raise NativeCallError("FRAMEWORK_INVALID_TOOL_CALLS")
    if type(calls) is not list or len(calls)!=1:
        raise NativeCallError("EXPECTED_EXACTLY_ONE_NATIVE_CALL")
    call=calls[0]
    if (type(call) is not dict or set(call) not in ({"name","args","id"},{"name","args","id","type"})
            or ("type" in call and call["type"]!="tool_call")
            or type(call["id"]) is not str):
        raise NativeCallError("INVALID_FRAMEWORK_CALL_ENVELOPE")
    # The existing native router validates the full envelope and exact args,
    # including the bounded correlation ID. It never uses that ID as authority.
    receipt=router.invoke({"id":call["id"],"function":{"name":call["name"],"arguments":call["args"]}},
                          dialect="ollama",request_id=request_id,parent_id=parent_id)
    return FrameworkToolResult(call["id"],receipt)
