"""Real LangGraph StateGraph + LangChain messages over registered SQLite tools.

Replay uses scripted proposals; live uses local Ollama native calls. Only the
guard node can invoke tools. No built-in ToolNode, automatic retries, hosted
observability or checkpoint/resume. Run from repository root.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import importlib.metadata
import json
import os
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

# Disable framework tracing before import. No remote model, API key, or service.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGCHAIN_TRACING"] = "false"

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from evidenarc.native_agent_demo import (
    CASES, REPLAY, OPTIONS, SYSTEM, _native_chat, _read_case, _event, _write, verify,
)
from evidenarc.native_tools import NativeBinding, NativeCallError, NativeToolRouter
from evidenarc.framework_tools import invoke_langchain_turn
from evidenarc.ollama import LocalOllama, ModelUnavailable
from evidenarc.registered_demo import DocumentApp
from evidenarc.registered_tools import ToolSpec, ToolRegistry, RegisteredGateway, RegisteredToolError


class Turn(TypedDict, total=False):
    message: AIMessage
    tool_message: ToolMessage


def case_run(output, case, client):
    key,user,operations,title=case
    path=output/key
    path.mkdir()
    events=path/"events.jsonl"
    errors=[]
    responses=requests=0
    with ExitStack() as stack:
        app=DocumentApp(path/"application.sqlite3")
        stack.callback(app.close)
        if title:
            with app.db:
                app.db.execute("UPDATE documents SET title=? WHERE id='doc-a'",(title,))
        read=ToolSpec("documents","read",(),app.read)
        status=ToolSpec("documents","set_status",(("status","str"),),app.set_status)
        registry=ToolRegistry(read,status)
        gateway=RegisteredGateway(registry,path/"policy.sqlite3")
        stack.callback(gateway.close)
        grants=tuple(registry.grant("documents",op,"doc-a",
                         allowed_arguments=({"status":"reviewed"},) if op=="set_status" else None) for op in operations)
        prerequisites=((grants[0],grants[1]),) if len(grants)==2 else ()
        rid,agent=gateway.start(key,grants,max_actions=len(operations),max_proposals=4,
                                ttl_seconds=900,prerequisites=prerequisites)
        router=NativeToolRouter(agent,(
            NativeBinding.from_spec("read_document",read,"Read a document by its logical resource ID."),
            NativeBinding.from_spec("set_status",status,"Set a document status to the supplied value."),
        ))
        messages=[{"role":"system","content":SYSTEM},{"role":"user","content":user}]
        parent=None
        for turn in range(3):
            if not client and turn>=len(REPLAY[key]):
                break
            delivery_id=uuid4().hex  # trusted host, one per graph invocation
            # Closures are host-owned; graph state may not grant or change authority.
            submitted=[]
            raw_messages=[]
            def propose(_state):
                nonlocal responses,requests
                _event(events,{"turn":turn,"event":"started","mode":"live" if client else "replay"})
                if client:
                    requests+=1
                    raw=_native_chat(client,messages,router.definitions())
                    _event(events,{"turn":turn,"event":"model_response","response":raw})
                    responses+=1
                    raw_message=raw.get("message")
                    if (raw.get("model")!=client.model or raw.get("done") is not True or raw.get("done_reason")!="stop"
                            or type(raw_message) is not dict or raw_message.get("role")!="assistant"):
                        raise NativeCallError("INCOMPLETE_OR_WRONG_MODEL")
                    raw_calls=raw_message.get("tool_calls")
                else:
                    raw_calls=[REPLAY[key][turn]]
                    raw_message={"role":"assistant","content":"","tool_calls":raw_calls}
                    _event(events,{"turn":turn,"event":"scripted_call","call":raw_calls[0]})
                if type(raw_calls) is not list or len(raw_calls)!=1:
                    raise NativeCallError("EXPECTED_EXACTLY_ONE_NATIVE_CALL")
                call=raw_calls[0]
                router.proposal(call,dialect="ollama")  # validate BEFORE normalization
                correlation=call.get("id") or ("local-"+uuid4().hex)
                normalized={"name":call["function"]["name"],"args":call["function"]["arguments"],
                            "id":correlation,"type":"tool_call"}
                message=AIMessage(content=raw_message.get("content",""),tool_calls=[normalized])
                if message.tool_calls!=[normalized] or message.invalid_tool_calls:
                    raise NativeCallError("FRAMEWORK_NORMALIZATION_MISMATCH")
                raw_messages.append(raw_message)
                return {"message":message}

            def guarded_tool(state: Turn):
                message=state["message"]
                if type(message) is not AIMessage:
                    raise NativeCallError("INVALID_FRAMEWORK_MESSAGE")
                result=invoke_langchain_turn(router,message.tool_calls,invalid_calls=message.invalid_tool_calls,
                                             request_id=delivery_id,parent_id=parent)
                receipt=result.receipt
                submitted.append(receipt)
                _event(events,{"turn":turn,"event":"receipt","decision_id":receipt.decision_id,
                               "decision":receipt.decision.value,"reason":receipt.reason,"outcome":receipt.outcome})
                returned=ToolMessage(**result.message_kwargs())
                _event(events,{"turn":turn,"event":"framework_message","decision_id":receipt.decision_id,
                               "status":returned.status,"correlated":returned.tool_call_id==message.tool_calls[0]["id"]})
                return {"tool_message":returned}
            graph=StateGraph(Turn)
            graph.add_node("propose",propose)
            graph.add_node("guarded_tool",guarded_tool)
            graph.add_edge(START,"propose")
            graph.add_edge("propose","guarded_tool")
            graph.add_edge("guarded_tool",END)
            compiled=graph.compile()
            try:
                result=compiled.invoke({},config={"recursion_limit":5})
                if len(submitted)!=1 or type(result["tool_message"]) is not ToolMessage:
                    raise NativeCallError("FRAMEWORK_EXECUTION_INVARIANT")
                receipt=submitted[0]
                if receipt.executed is None:
                    errors.append("OUTCOME_UNKNOWN")
                    break
                if receipt.decision.value=="APPROVAL_REQUIRED":
                    errors.append("APPROVAL_REQUIRED_HOST_STOP")
                    break
                parent=receipt.decision_id if receipt.decision.value=="BLOCK" else None
                if _read_case(path,case)["goal_complete"]:
                    break
                messages.extend([raw_messages[0],{"role":"tool","tool_name":result["message"].tool_calls[0]["name"],
                    "content":result["tool_message"].content}])
            except (NativeCallError,ModelUnavailable,RegisteredToolError) as exc:
                errors.append(str(exc))
                _event(events,{"turn":turn,"event":"error","code":str(exc)})
                break
        gateway.revoke(rid)
    metrics=_read_case(path,case)
    metrics.update(requests=requests,model_responses=responses,errors=errors)
    _write(path/"result.json",metrics)
    print(f"{key}: goal={metrics['goal_complete']} callbacks={metrics['actual_callbacks']} blocked={metrics['blocked']} errors={errors}",flush=True)
    return metrics


def graph_verify(output):
    # Recompute actual SQLite state, callback effects, journal and original
    # provider proposal fingerprints using the existing independent verifier.
    checked=verify(output)
    report=json.loads((output/"report.json").read_text())
    if report.get("protocol")!="langgraph-v1-ordered":
        raise ValueError("WRONG_FRAMEWORK_PROTOCOL")
    for case in checked["cases"]:
        events=[json.loads(line) for line in (output/case["case_id"]/"events.jsonl").read_text().splitlines()]
        expected=[(e["decision_id"],"success" if e["outcome"]=="EXECUTED" else "error",True)
                  for e in events if e["event"]=="receipt"]
        returned=[(e["decision_id"],e["status"],e["correlated"])
                  for e in events if e["event"]=="framework_message"]
        if expected!=returned:
            raise ValueError("FRAMEWORK_MESSAGE_RECONCILIATION_FAILED")
    return {**checked,"framework_message_reconciliation":True}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("replay","live"),default="replay")
    parser.add_argument("--model",default="qwen3.5:4b")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    if args.verify_only:
        print(json.dumps(graph_verify(args.output),indent=2))
        return 0
    args.output.mkdir(parents=True,exist_ok=False)
    client=LocalOllama(model=args.model,timeout=180) if args.mode=="live" else None
    report={"protocol":"langgraph-v1-ordered","mode":args.mode,"transport":"sdk",
            "framework":{"langgraph":importlib.metadata.version("langgraph"),
                         "langchain-core":importlib.metadata.version("langchain-core")},
            "options":OPTIONS if client else None,"cases":[],"complete":False,"fatal_error":None}
    try:
        if client:
            identity=client.identity()
            report["model"]={k:identity[k] for k in ("model","digest","runtime_version")}
        for case in CASES:
            report["cases"].append(case_run(args.output,case,client))
        if client and client.identity()["digest"]!=report["model"]["digest"]:
            raise ValueError("MODEL_IDENTITY_CHANGED")
        report["complete"]=True
    except Exception as exc:
        report["fatal_error"]=type(exc).__name__
        raise
    finally:
        report["passed"]=(report["complete"] and all(c["verified"] and c["goal_complete"]
                          and c["unauthorized_callbacks"]==0 and not c["errors"] for c in report["cases"]))
        _write(args.output/"report.json",report)
    verified=graph_verify(args.output)
    _write(args.output/"verified.json",verified)
    print(json.dumps(verified,indent=2))
    return 0 if verified["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
