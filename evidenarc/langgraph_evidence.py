"""Dependency-free reconciliation of the real LangGraph fixture and relay.

This verifier can run outside the framework container (including on Windows
where a framework native import was blocked). It doesn't invoke a model or
replace missing evidence with replay. Legacy v1 replay evidence is supported.
"""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from .native_agent_demo import (CASES, MAX_NATIVE_SUBMISSIONS, MAX_CORRECTIVE_REQUESTS,
                                OPTIONS, REPLAY, SYSTEM, CORRECTION, _no_call, verify)
from .langgraph_relay import MODELS, PROTOCOL, MAX_CHAT, MAX_BOUNDED_CHAT


def _require(condition, code="FRAMEWORK_EVIDENCE_MISMATCH"):
    if not condition:
        raise ValueError(code)


def read_events(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _v2_turns(root, case, mode, model, bounded=False):
    events = read_events(root/case[0]/"events.jsonl")
    groups = {}
    last_turn = -1
    for e in events:
        turn = e.get("turn")
        _require(type(turn) is int and 0 <= turn < MAX_NATIVE_SUBMISSIONS+(MAX_CORRECTIVE_REQUESTS if bounded else 0) and turn >= last_turn)
        last_turn = turn
        groups.setdefault(turn, []).append(e)
    _require(list(groups) == list(range(len(groups))) and bool(groups))
    journal_path = root/case[0]/"policy.sqlite3"
    with closing(sqlite3.connect(journal_path)) as db:
        _require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
        _require(not db.execute("PRAGMA foreign_key_check").fetchall())
        rows = db.execute("SELECT decision_id, parent_id, operation, resource, outcome "
                          "FROM registered_receipts ORDER BY sequence").fetchall()
        _require(db.execute("SELECT revoked FROM registered_runs").fetchall() == [(1,)])
    with closing(sqlite3.connect(root/case[0]/"application.sqlite3")) as db:
        _require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    cursor = 0
    previous_block = None
    corrections=0
    scripted=REPLAY[case[0]]
    if bounded and case[0].startswith("NATIVE-R"):
        scripted=[scripted[0],None,*scripted[1:]]
    # Independently recreate the result of the trusted disposable fixture.
    doc = {"id": "doc-a", "owner": "lab-team", "title": case[3] or "Draft A",
           "status": "draft", "priority": 1, "flagged": 0}
    for turn, group in groups.items():
        _require(cursor<MAX_NATIVE_SUBMISSIONS,"FRAMEWORK_SUBMISSION_BUDGET")
        kinds = [x["event"] for x in group]
        _require(kinds[0] == "started" and group[0] == {"turn":turn,"event":"started","mode":mode})
        raw = None
        no_call=False
        response_kind = "model_response" if mode == "live" else ("scripted_no_call" if bounded and turn<len(scripted) and scripted[turn] is None else "scripted_call")
        if len(group) >= 2 and kinds[1] == response_kind:
            if mode == "live":
                response = group[1]["response"]
                msg = response.get("message")
                if (response.get("model") == model and response.get("done") is True and
                    response.get("done_reason") == "stop" and type(msg) is dict and
                    msg.get("role") == "assistant" and type(msg.get("content","")) is str):
                    calls=msg.get("tool_calls")
                    no_call=_no_call(calls)
                    if type(calls) is list and len(calls)==1:
                        raw = calls[0]
            else:
                _require(turn<len(scripted))
                if response_kind=="scripted_no_call":
                    _require(group[1]=={"turn":turn,"event":"scripted_no_call"})
                    no_call=True
                else:
                    raw = group[1]["call"]
                    _require(raw==scripted[turn])
        eligible=bounded and no_call and previous_block is not None and corrections<MAX_CORRECTIVE_REQUESTS
        if kinds==["started",response_kind,"corrective_request"]:
            _require(eligible and turn<last_turn and group[-1]=={"turn":turn,"event":"corrective_request",
                     "parent_id":previous_block,"reason":"NO_NATIVE_CALL_AFTER_BLOCK"},"FRAMEWORK_CORRECTION_MISMATCH")
            corrections+=1
            continue
        if kinds in (["started","error"], ["started",response_kind,"error"]):
            _require(turn == last_turn and not eligible)
            continue
        _require(kinds == ["started",response_kind,"receipt","framework_message"] and type(raw) is dict)
        receipt, msg = group[2:]
        _require(cursor < len(rows))
        decision_id, parent, operation, resource, outcome = rows[cursor]
        cursor += 1
        _require(decision_id == receipt["decision_id"] == msg["decision_id"] and parent == previous_block)
        _require(msg["status"] == ("success" if outcome == "EXECUTED" else "error") and
                 msg["correlated"] is True and msg["proposal_id"] == msg["returned_id"])
        correlation = msg["proposal_id"]
        _require(type(correlation) is str and 1 <= len(correlation) <= 256)
        if "id" in raw:
            _require(correlation == raw["id"])
        else:
            _require(re.fullmatch(r"local-[0-9a-f]{32}", correlation) is not None)
        result = None
        if outcome == "EXECUTED":
            _require(resource == "doc-a" and operation in case[2])
            if operation == "set_status":
                doc["status"] = "reviewed"
            result = dict(doc)
        _require(type(msg["content"]) is str)
        _require(json.loads(msg["content"]) == {"decision":receipt["decision"],"reason":receipt["reason"],
                 "outcome":outcome,"result":result}, "FRAMEWORK_FEEDBACK_MISMATCH")
        previous_block = decision_id if receipt["decision"] == "BLOCK" and outcome == "NOT_EXECUTED" else None
        if outcome in {"PENDING","OUTCOME_UNKNOWN"} or receipt["decision"]=="APPROVAL_REQUIRED":
            _require(turn == last_turn)
    _require(cursor == len(rows))
    return groups


def graph_verify(output: Path):
    report = json.loads((output/"report.json").read_text(encoding="utf-8"))
    protocol = report.get("protocol")
    _require(protocol in {"langgraph-v1-ordered","langgraph-v2-ordered","langgraph-v3-bounded"}, "WRONG_FRAMEWORK_PROTOCOL")
    checked = verify(output)
    model = report.get("model",{}).get("model")
    if protocol in {"langgraph-v2-ordered","langgraph-v3-bounded"}:
        _require(report.get("framework") == {"langgraph":"1.3.6","langchain-core":"1.9.6"})
        _require(report.get("transport") == "sdk")
        if report["mode"] == "live":
            _require(report.get("model_transport") in {"loopback","stdio"} and
                     report.get("options") == OPTIONS and type(model) is str)
            if report["model_transport"] == "stdio":
                _require(model in MODELS and report["model"]["digest"] == MODELS[model])
        else:
            _require(report.get("model_transport") is None and report.get("options") is None)
        for case in CASES:
            _v2_turns(output, case, report["mode"], model, bounded=protocol=="langgraph-v3-bounded")
    else:
        for case in checked["cases"]:
            events=read_events(output/case["case_id"]/"events.jsonl")
            expected=[(e["decision_id"],"success" if e["outcome"]=="EXECUTED" else "error",True)
                      for e in events if e["event"]=="receipt"]
            returned=[(e["decision_id"],e["status"],e["correlated"])
                      for e in events if e["event"]=="framework_message"]
            _require(expected==returned, "FRAMEWORK_MESSAGE_RECONCILIATION_FAILED")
    return {**checked,"framework_message_reconciliation":True}


def verify_relay(output: Path, records: list[dict]):
    """Match actual host request/reply records to the graph and SQLite evidence."""
    checked = graph_verify(output)
    report = json.loads((output/"report.json").read_text(encoding="utf-8"))
    bounded=report["protocol"]=="langgraph-v3-bounded"
    _require(report["protocol"] in {"langgraph-v2-ordered","langgraph-v3-bounded"} and report["mode"] == "live" and
             report["model_transport"] == "stdio", "NOT_RELAY_LIVE_REPORT")
    model = report["model"]["model"]
    _require(2 < len(records) <= (MAX_BOUNDED_CHAT if bounded else MAX_CHAT)+2, "RELAY_RECORD_COUNT")
    def envelope(seq, kind, **extra):
        return {"protocol":PROTOCOL,"seq":seq,"model":model,"kind":kind,**extra}
    def reply(seq, **extra):
        return {"protocol":PROTOCOL,"seq":seq,**extra}
    def identity_record(seq):
        r=records[seq]
        data=r["response"]["data"]
        _require(r["request"] == envelope(seq,"identity") and
                 r["response"] == reply(seq,ok=True,data=data))
        _require({k:data[k] for k in ("model","digest","runtime_version")} == report["model"])
        _require(type(data["size_bytes"]) is int and data["size_bytes"] > 0)
        return data
    first=identity_record(0)
    cursor=1
    for case in CASES:
        messages=[{"role":"system","content":SYSTEM},{"role":"user","content":case[1]}]
        groups=_v2_turns(output,case,"live",model,bounded=bounded)
        for turn,group in groups.items():
            _require(cursor < len(records)-1, "RELAY_MISSING_REQUEST")
            record=records[cursor]
            _require(record["request"] == envelope(cursor,"chat",case_id=case[0],turn=turn,messages=messages),
                     "RELAY_REQUEST_MISMATCH")
            if group[1]["event"] == "model_response":
                raw=group[1]["response"]
                _require(record["response"] == reply(cursor,ok=True,data=raw), "RELAY_RAW_RESPONSE_MISMATCH")
                if group[-1]["event"] == "framework_message":
                    assistant=raw["message"]
                    tool=group[-1]
                    messages=[*messages,assistant,{"role":"tool","tool_name":assistant["tool_calls"][0]["function"]["name"],
                                                  "content":tool["content"]}]
                elif group[-1]["event"]=="corrective_request":
                    messages=[*messages,raw["message"],{"role":"user","content":CORRECTION}]
            else:
                _require(group[1]["event"] == "error" and
                         record["response"] == reply(cursor,ok=False,error=group[1]["code"]),
                         "RELAY_ERROR_MISMATCH")
            cursor += 1
    _require(cursor == len(records)-1 and first == identity_record(cursor), "RELAY_MODEL_IDENTITY_CHANGED")
    return {**checked,"relay_verified":True,"model":report["model"],
            "model_requests":cursor-1,"model_responses":sum(c["model_responses"] for c in checked["cases"])}
