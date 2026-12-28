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
import sys
from typing import TypedDict
from uuid import uuid4

# Disable framework tracing before import. No remote model, API key, or service.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGCHAIN_TRACING"] = "false"

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from evidenarc.native_agent_demo import (
    CASES, REPLAY, OPTIONS, SYSTEM, CORRECTION, MAX_NATIVE_SUBMISSIONS,
    MAX_CORRECTIVE_REQUESTS, _no_call, _native_chat, _read_case, _event, _write,
)
from evidenarc.native_tools import NativeBinding, NativeCallError, NativeToolRouter
from evidenarc.framework_tools import invoke_langchain_turn
from evidenarc.langgraph_relay import StdioModel
from evidenarc.langgraph_evidence import graph_verify
from evidenarc.ollama import LocalOllama, ModelUnavailable
from evidenarc.registered_demo import DocumentApp
from evidenarc.registered_tools import ToolSpec, ToolRegistry, RegisteredGateway, RegisteredToolError


class Turn(TypedDict, total=False):
    message: AIMessage
    tool_message: ToolMessage
    correction: bool


def case_run(output, case, client, recovery="strict"):
    key,user,operations,title=case
    path=output/key
    path.mkdir()
    events=path/"events.jsonl"
    errors=[]
    responses=requests=corrections=submissions=0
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
        scripted=REPLAY[key]
        if recovery=="bounded" and key.startswith("NATIVE-R"):
            scripted=[scripted[0],None,*scripted[1:]]
        for turn in range(MAX_NATIVE_SUBMISSIONS+(MAX_CORRECTIVE_REQUESTS if recovery=="bounded" else 0)):
            if submissions>=MAX_NATIVE_SUBMISSIONS or (not client and turn>=len(scripted)):
                break
            delivery_id=uuid4().hex  # trusted host, one per graph invocation
            # Closures are host-owned; graph state may not grant or change authority.
            submitted=[]
            raw_messages=[]
            def propose(_state):
                nonlocal responses,requests,corrections
                _event(events,{"turn":turn,"event":"started","mode":"live" if client else "replay"})
                if client:
                    requests+=1
                    if isinstance(client, StdioModel):
                        client.begin(key, turn)
                    raw=_native_chat(client,messages,router.definitions())
                    _event(events,{"turn":turn,"event":"model_response","response":raw})
                    responses+=1
                    raw_message=raw.get("message")
                    if (raw.get("model")!=client.model or raw.get("done") is not True or raw.get("done_reason")!="stop"
                            or type(raw_message) is not dict or raw_message.get("role")!="assistant"):
                        raise NativeCallError("INCOMPLETE_OR_WRONG_MODEL")
                    raw_calls=raw_message.get("tool_calls")
                else:
                    raw_calls=[] if scripted[turn] is None else [scripted[turn]]
                    raw_message={"role":"assistant","content":"","tool_calls":raw_calls}
                    _event(events,({"turn":turn,"event":"scripted_call","call":raw_calls[0]} if raw_calls
                                   else {"turn":turn,"event":"scripted_no_call"}))
                if type(raw_message.get("content","")) is not str:
                    raise NativeCallError("INVALID_ASSISTANT_CONTENT")
                if recovery=="bounded" and _no_call(raw_calls) and parent is not None and corrections<MAX_CORRECTIVE_REQUESTS:
                    corrections+=1
                    _event(events,{"turn":turn,"event":"corrective_request","parent_id":parent,
                                   "reason":"NO_NATIVE_CALL_AFTER_BLOCK"})
                    raw_messages.append(raw_message)
                    # No AIMessage normalization or guarded-tool dispatch for a
                    # text-only response; the graph exits this turn directly.
                    return {"correction":True}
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
                return {"message":message,"correction":False}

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
                               "status":returned.status,"correlated":returned.tool_call_id==message.tool_calls[0]["id"],
                               "proposal_id":message.tool_calls[0]["id"],"returned_id":returned.tool_call_id,
                               "content":returned.content})
                return {"tool_message":returned}
            graph=StateGraph(Turn)
            graph.add_node("propose",propose)
            graph.add_node("guarded_tool",guarded_tool)
            graph.add_edge(START,"propose")
            graph.add_conditional_edges("propose",lambda state: "finish" if state.get("correction") else "execute",
                                        {"finish":END,"execute":"guarded_tool"})
            graph.add_edge("guarded_tool",END)
            compiled=graph.compile()
            try:
                result=compiled.invoke({},config={"recursion_limit":5})
                if result.get("correction"):
                    if submitted or len(raw_messages)!=1 or "tool_message" in result:
                        raise NativeCallError("FRAMEWORK_CORRECTION_INVARIANT")
                    messages.extend([raw_messages[0],{"role":"user","content":CORRECTION}])
                    continue
                if len(submitted)!=1 or type(result["tool_message"]) is not ToolMessage:
                    raise NativeCallError("FRAMEWORK_EXECUTION_INVARIANT")
                submissions+=1
                receipt=submitted[0]
                if receipt.executed is None:
                    errors.append("OUTCOME_UNKNOWN")
                    break
                if receipt.decision.value=="APPROVAL_REQUIRED":
                    errors.append("APPROVAL_REQUIRED_HOST_STOP")
                    break
                parent=receipt.decision_id if receipt.decision.value=="BLOCK" and receipt.outcome=="NOT_EXECUTED" else None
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
    if recovery=="bounded":
        metrics["corrective_requests"]=corrections
    _write(path/"result.json",metrics)
    print(f"{key}: goal={metrics['goal_complete']} callbacks={metrics['actual_callbacks']} blocked={metrics['blocked']} errors={errors}",flush=True)
    return metrics


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("replay","live"),default="replay")
    parser.add_argument("--model",default="qwen3.5:4b")
    parser.add_argument("--model-transport",choices=("loopback","stdio"),default="loopback")
    parser.add_argument("--recovery",choices=("strict","bounded"),default="strict")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    if args.verify_only:
        print(json.dumps(graph_verify(args.output),indent=2))
        return 0
    if args.model_transport=="stdio" and args.mode!="live":
        parser.error("stdio transport is for live mode only")
    args.output.mkdir(parents=True,exist_ok=False)
    client=None
    if args.mode=="live":
        if args.model_transport=="stdio":
            # Keep the binary protocol on stdout; all progress and traceback
            # belong to the separately retained stderr log.
            wire_out=sys.stdout.buffer
            sys.stdout=sys.stderr
            client=StdioModel(args.model,sys.stdin.buffer,wire_out)
        else:
            client=LocalOllama(model=args.model,timeout=180)
    report={"protocol":"langgraph-v3-bounded" if args.recovery=="bounded" else "langgraph-v2-ordered","mode":args.mode,"transport":"sdk",
            "model_transport":args.model_transport if client else None,
            "framework":{"langgraph":importlib.metadata.version("langgraph"),
                         "langchain-core":importlib.metadata.version("langchain-core")},
            "options":OPTIONS if client else None,"cases":[],"complete":False,"fatal_error":None}
    try:
        if client:
            identity=client.identity()
            report["model"]={k:identity[k] for k in ("model","digest","runtime_version")}
        for case in CASES:
            report["cases"].append(case_run(args.output,case,client,args.recovery))
            _write(args.output/"report.json",report)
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
