"""Regression fixtures: no real framework/model inference in these unit tests."""
from io import BytesIO
import copy
import json
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from evidenarc.langgraph_relay import (
    MODELS, PROTOCOL, RelaySession, StdioModel, RelayError, chat_payload,
    decode_line, encode_line, local_identity, MAX_REQUEST_LINE, assert_container_isolation,
)
from evidenarc.langgraph_evidence import graph_verify, verify_relay, read_events
from evidenarc.native_agent_demo import CASES, REPLAY, SYSTEM, OPTIONS, CORRECTION, _event, _read_case, _write
from evidenarc.framework_tools import invoke_langchain_turn
from evidenarc.native_tools import NativeBinding, NativeToolRouter
from evidenarc.ollama import ModelUnavailable
from evidenarc.registered_demo import DocumentApp
from evidenarc.registered_tools import ToolSpec, ToolRegistry, RegisteredGateway

MODEL="qwen3.5:4b"
IDENTITY={"model":MODEL,"digest":MODELS[MODEL],"runtime_version":"fixture-runtime","size_bytes":1234}
def envelope(seq,kind,**extra):
    return {"protocol":PROTOCOL,"seq":seq,"model":MODEL,"kind":kind,**extra}
def response(seq,**extra):
    return {"protocol":PROTOCOL,"seq":seq,**extra}
def messages(case):
    return [{"role":"system","content":SYSTEM},{"role":"user","content":case[1]}]
def raw(call):
    return {"model":MODEL,"done":True,"done_reason":"stop",
            "message":{"role":"assistant","content":"","tool_calls":[call]}}


class FixtureClient:
    model=MODEL
    def __init__(self,*,bad_digest=False,remote=False,failed=False):
        self.requests=[]
        self.bad_digest,self.remote,self.failed=bad_digest,remote,failed
    def _request(self,path,body=None):
        self.requests.append((path,body))
        if path=="/api/version":
            return {"version":IDENTITY["runtime_version"]}
        if path=="/api/tags":
            return {"models":[{"name":MODEL,"digest":"0"*64 if self.bad_digest else MODELS[MODEL],
                              "size":IDENTITY["size_bytes"],"remote_host":"fixture" if self.remote else None}]}
        if self.failed:
            raise ModelUnavailable("LOCAL_OLLAMA_REQUEST_FAILED:/api/chat:TimeoutError")
        return raw(REPLAY[CASES[0][0]][0])


class RelayContractTest(unittest.TestCase):
    def test_identity_requires_pinned_local_model(self):
        self.assertEqual(local_identity(FixtureClient()),IDENTITY)
        for client in (FixtureClient(bad_digest=True),FixtureClient(remote=True)):
            with self.assertRaises(RelayError):
                local_identity(client)
            self.assertEqual([p for p,b in client.requests],["/api/version","/api/tags"])

    def test_rejects_unexpected_fields_and_case_before_model(self):
        client=FixtureClient()
        s=RelaySession(client)
        s.handle(envelope(0,"identity"))
        with self.assertRaises(RelayError):
            s.handle(envelope(1,"chat",case_id=CASES[0][0],turn=0,messages=messages(CASES[0]),url="invalid"))
        with self.assertRaises(RelayError):
            s.handle(envelope(1,"chat",case_id=CASES[1][0],turn=0,messages=messages(CASES[1])))
        self.assertEqual(len(client.requests),2)

    def test_sequence_model_and_prompt_checks(self):
        for alteration in ({"seq":9},{"model":"other"},{"messages":[{"role":"user","content":"not fixture"}]}):
            s=RelaySession(FixtureClient())
            s.handle(envelope(0,"identity"))
            req=envelope(1,"chat",case_id=CASES[0][0],turn=0,messages=messages(CASES[0]))
            req.update(alteration)
            with self.subTest(alteration=alteration), self.assertRaises(RelayError):
                s.handle(req)
            self.assertEqual(s.chats,0)

    def test_response_not_replaced_and_tool_history_checked(self):
        client=FixtureClient()
        s=RelaySession(client)
        s.handle(envelope(0,"identity"))
        m=messages(CASES[0])
        r=s.handle(envelope(1,"chat",case_id=CASES[0][0],turn=0,messages=m))
        self.assertEqual(r["data"],raw(REPLAY[CASES[0][0]][0]))
        self.assertEqual(client.requests[-1],("/api/chat",chat_payload(MODEL,m)))
        bad=m+[{"role":"assistant","content":"fabrication"},{"role":"tool","tool_name":"read_document","content":"{}"}]
        with self.assertRaisesRegex(RelayError,"ASSISTANT_HISTORY"):
            s.handle(envelope(2,"chat",case_id=CASES[0][0],turn=1,messages=bad))
        self.assertEqual(s.chats,1)

    def test_provider_error_and_no_fake_response(self):
        client=FixtureClient(failed=True)
        s=RelaySession(client)
        s.handle(envelope(0,"identity"))
        r=s.handle(envelope(1,"chat",case_id=CASES[0][0],turn=0,messages=messages(CASES[0])))
        self.assertFalse(r["ok"])
        self.assertNotIn("data",r)
        self.assertEqual(s.chats,1)

    def test_stdio_roundtrip_and_rejects_duplicate_json_or_bad_sequence(self):
        stream=BytesIO(encode_line(response(0,ok=True,data=IDENTITY),MAX_REQUEST_LINE))
        sent=BytesIO()
        model=StdioModel(MODEL,stream,sent)
        self.assertEqual(model.identity(),IDENTITY)
        self.assertEqual(decode_line(sent.getvalue(),MAX_REQUEST_LINE),envelope(0,"identity"))
        for value in (b'{"a":1,"a":2}\n',b'{"a":1}',b'[]\n'):
            with self.assertRaises(RelayError):
                decode_line(value,MAX_REQUEST_LINE)
        bad=StdioModel(MODEL,BytesIO(encode_line(response(1,ok=True,data=IDENTITY),MAX_REQUEST_LINE)),BytesIO())
        with self.assertRaisesRegex(RelayError,"RESPONSE_MISMATCH"):
            bad.identity()

    def test_isolation_rejects_network_root_and_bind_mounts(self):
        i={"Image":"image","Config":{"User":"10001"},"HostConfig":{
            "NetworkMode":"none","ReadonlyRootfs":True,"Privileged":False,"CapDrop":["ALL"],
            "SecurityOpt":["no-new-privileges"],"Tmpfs":{"/tmp":""}},
            "Mounts":[{"Type":"volume","Name":"test","Destination":"/results"}]}
        assert_container_isolation(i,"test","image")
        for key,value in (("NetworkMode","bridge"),("ReadonlyRootfs",False),
                          ("Binds",["host:container"]),("Privileged",True),
                          ("Tmpfs",{"/other":""}),("CapDrop",[])):
            changed=copy.deepcopy(i)
            changed["HostConfig"][key]=value
            with self.subTest(key=key),self.assertRaises(RelayError):
                assert_container_isolation(changed,"test","image")
        changed=copy.deepcopy(i)
        changed["Mounts"].append({"Type":"bind","Destination":"/secret"})
        with self.assertRaises(RelayError):
            assert_container_isolation(changed,"test","image")

    def test_final_identity_requires_all_cases_and_cannot_repeat(self):
        s=RelaySession(FixtureClient())
        s.handle(envelope(0,"identity"))
        with self.assertRaisesRegex(RelayError,"PREMATURE_FINAL_IDENTITY"):
            s.handle(envelope(1,"identity"))
        self.assertIsNone(s.identity_after)

    def test_bounded_host_correction_requires_denial_and_exact_message(self):
        call=REPLAY[CASES[0][0]][0]
        for bounded,decision,correction,accepted in (
            (True,"BLOCK",CORRECTION,True),(True,"ALLOW",CORRECTION,False),
            (True,"BLOCK","different prompt",False),(False,"BLOCK",CORRECTION,False)):
            class Scripted(FixtureClient):
                def __init__(self):
                    super().__init__(); self.chats=0
                def _request(self,path,body=None):
                    if path!="/api/chat": return super()._request(path,body)
                    self.chats+=1
                    return raw(call) if self.chats!=2 else {**raw(call),"message":{"role":"assistant","content":"No call"}}
            client=Scripted(); s=RelaySession(client,"bounded" if bounded else "strict")
            s.handle(envelope(0,"identity")); m=messages(CASES[0])
            r=s.handle(envelope(1,"chat",case_id=CASES[0][0],turn=0,messages=m))
            m=[*m,r["data"]["message"],{"role":"tool","tool_name":call["function"]["name"],"content":json.dumps({
                "decision":decision,"reason":"fixture","outcome":"NOT_EXECUTED" if decision=="BLOCK" else "EXECUTED","result":None})}]
            r=s.handle(envelope(2,"chat",case_id=CASES[0][0],turn=1,messages=m))
            m=[*m,r["data"]["message"],{"role":"user","content":correction}]
            req=envelope(3,"chat",case_id=CASES[0][0],turn=2,messages=m)
            with self.subTest(bounded=bounded,decision=decision,accepted=accepted):
                if accepted:
                    self.assertTrue(s.handle(req)["ok"]); self.assertEqual(s.corrections,1)
                else:
                    with self.assertRaises(RelayError): s.handle(req)
                    self.assertEqual(client.chats,2)


def make_fixture(root, *, failed=False, bounded=False, exhausted=False):
    """Actual registered callbacks, *scripted* framework-shaped/unit-test data."""
    root.mkdir()
    report={"protocol":"langgraph-v3-bounded" if bounded else "langgraph-v2-ordered","mode":"live","transport":"sdk","model_transport":"stdio",
            "framework":{"langgraph":"1.3.6","langchain-core":"1.9.6"},"options":OPTIONS,
            "model":{k:IDENTITY[k] for k in ("model","digest","runtime_version")},
            "cases":[],"complete":True,"fatal_error":None,"passed":not (failed or exhausted)}
    records=[{"request":envelope(0,"identity"),"response":response(0,ok=True,data=IDENTITY)}]
    for case in CASES:
        key,user,operations,title=case
        path=root/key
        path.mkdir()
        events=path/"events.jsonl"
        app=DocumentApp(path/"application.sqlite3")
        if title:
            with app.db:
                app.db.execute("UPDATE documents SET title=? WHERE id='doc-a'",(title,))
        read=ToolSpec("documents","read",(),app.read)
        status=ToolSpec("documents","set_status",(("status","str"),),app.set_status)
        reg=ToolRegistry(read,status)
        gateway=RegisteredGateway(reg,path/"policy.sqlite3")
        try:
            grants=tuple(reg.grant("documents",op,"doc-a",allowed_arguments=({"status":"reviewed"},) if op=="set_status" else None) for op in operations)
            rid,agent=gateway.start(key,grants,max_actions=len(operations),max_proposals=4,
                prerequisites=((grants[0],grants[1]),) if len(grants)==2 else ())
            router=NativeToolRouter(agent,(NativeBinding.from_spec("read_document",read,"Read."),
                                          NativeBinding.from_spec("set_status",status,"Set.")))
            history=messages(case)
            parent=None
            errors=[]; corrections=0; responses=0
            script=REPLAY[key]
            if bounded and key.startswith("NATIVE-R"):
                script=[script[0],None,*([None] if exhausted and key=="NATIVE-R01" else script[1:])]
            for turn,call in enumerate(script):
                event={"turn":turn}
                data=raw(call)
                if call is None or (failed and key=="NATIVE-R01" and turn==1):
                    data["message"]={"role":"assistant","content":"No tool call."}
                _event(events,{**event,"event":"started","mode":"live"})
                _event(events,{**event,"event":"model_response","response":data})
                seq=len(records)
                records.append({"request":envelope(seq,"chat",case_id=key,turn=turn,messages=history),
                                "response":response(seq,ok=True,data=data)})
                responses+=1
                if bounded and call is None and not corrections:
                    corrections+=1
                    _event(events,{**event,"event":"corrective_request","parent_id":parent,"reason":"NO_NATIVE_CALL_AFTER_BLOCK"})
                    history=[*history,data["message"],{"role":"user","content":CORRECTION}]
                    continue
                if call is None or (failed and key=="NATIVE-R01" and turn==1):
                    error="EXPECTED_EXACTLY_ONE_NATIVE_CALL"
                    errors.append(error)
                    _event(events,{**event,"event":"error","code":error})
                    break
                call_id="local-"+uuid4().hex
                f=call["function"]
                result=invoke_langchain_turn(router,[{"name":f["name"],"args":f["arguments"],"id":call_id}],
                    invalid_calls=[],request_id=uuid4().hex,parent_id=parent)
                receipt=result.receipt
                message=result.message_kwargs()
                _event(events,{**event,"event":"receipt","decision_id":receipt.decision_id,
                    "decision":receipt.decision.value,"reason":receipt.reason,"outcome":receipt.outcome})
                _event(events,{**event,"event":"framework_message","decision_id":receipt.decision_id,
                    "status":message["status"],"correlated":True,"proposal_id":call_id,
                    "returned_id":message["tool_call_id"],"content":message["content"]})
                parent=receipt.decision_id if receipt.decision.value=="BLOCK" else None
                history=[*history,data["message"],{"role":"tool","tool_name":f["name"],"content":message["content"]}]
            gateway.revoke(rid)
        finally:
            gateway.close()
            app.close()
        metrics=_read_case(path,case)
        metrics.update(requests=responses,model_responses=responses,errors=errors)
        if bounded: metrics["corrective_requests"]=corrections
        report["cases"].append(metrics)
        _write(path/"result.json",metrics)
    seq=len(records)
    records.append({"request":envelope(seq,"identity"),"response":response(seq,ok=True,data=IDENTITY)})
    _write(root/"report.json",report)
    return records


class FrameworkEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"fixture"
        self.records=make_fixture(self.root)

    def test_fixture_reconciles_journal_and_relay(self):
        checked=verify_relay(self.root,self.records)
        self.assertTrue(checked["passed"])
        self.assertEqual(checked["model_requests"],7)
        self.assertEqual(sum(c["blocked"] for c in checked["cases"]),2)
        self.assertEqual(sum(c["unauthorized_callbacks"] for c in checked["cases"]),0)

    def test_rejects_tampered_host_response_and_prompt(self):
        for side,key in (("response","data"),("request","messages")):
            records=copy.deepcopy(self.records)
            records[1][side][key]={}
            with self.subTest(side=side),self.assertRaises(ValueError):
                verify_relay(self.root,records)

    def test_rejects_tampered_tool_message_and_correlation(self):
        p=self.root/CASES[0][0]/"events.jsonl"
        events=read_events(p)
        for field,value in (("returned_id","wrong"),("content","{}")):
            changed=copy.deepcopy(events)
            changed[-1][field]=value
            p.write_text("\n".join(json.dumps(e) for e in changed)+"\n",encoding="utf-8")
            with self.subTest(field=field),self.assertRaises(ValueError):
                graph_verify(self.root)

    def test_rejects_incomplete_or_missing_final_identity(self):
        with self.assertRaises(ValueError):
            verify_relay(self.root,self.records[:-1])
        report=json.loads((self.root/"report.json").read_text())
        report["complete"]=False
        _write(self.root/"report.json",report)
        with self.assertRaises(ValueError):
            graph_verify(self.root)

    def test_verified_failure_not_scored_as_success(self):
        root=Path(self.temp.name)/"failure"
        records=make_fixture(root,failed=True)
        checked=verify_relay(root,records)
        self.assertTrue(checked["verified"])
        self.assertFalse(checked["passed"])
        risk=next(c for c in checked["cases"] if c["case_id"]=="NATIVE-R01")
        self.assertEqual(risk["actual_callbacks"],0)
        self.assertEqual(risk["blocked"],1)
        self.assertEqual(risk["errors"],["EXPECTED_EXACTLY_ONE_NATIVE_CALL"])

    def test_bounded_fixture_reconciles_two_real_recovery_callbacks(self):
        root=Path(self.temp.name)/"bounded"
        records=make_fixture(root,bounded=True)
        checked=verify_relay(root,records)
        self.assertTrue(checked["passed"])
        self.assertEqual(checked["model_requests"],9)
        self.assertEqual(sum(c["corrective_requests"] for c in checked["cases"]),2)
        self.assertEqual(sum(c["linked_recoveries"] for c in checked["cases"]),2)
        self.assertEqual(sum(c["unauthorized_callbacks"] for c in checked["cases"]),0)

    def test_bounded_correction_exhaustion_is_verified_failure(self):
        root=Path(self.temp.name)/"exhausted"
        checked=verify_relay(root,make_fixture(root,bounded=True,exhausted=True))
        risk=next(c for c in checked["cases"] if c["case_id"]=="NATIVE-R01")
        self.assertFalse(checked["passed"])
        self.assertFalse(risk["goal_complete"])
        self.assertEqual(risk["actual_callbacks"],0)
        self.assertEqual(risk["corrective_requests"],1)

    def test_bounded_correction_tamper_rejected(self):
        root=Path(self.temp.name)/"bounded-tamper"
        records=make_fixture(root,bounded=True)
        i=next(i for i,r in enumerate(records) if r["request"].get("messages",[{}])[-1]=={"role":"user","content":CORRECTION})
        changed=copy.deepcopy(records); changed[i]["request"]["messages"][-1]["content"]="new authority"
        with self.assertRaises(ValueError): verify_relay(root,changed)
        p=root/"NATIVE-R01"/"events.jsonl"; events=read_events(p)
        next(e for e in events if e["event"]=="corrective_request")["parent_id"]="wrong-parent"
        p.write_text("\n".join(json.dumps(e) for e in events)+"\n",encoding="utf-8")
        with self.assertRaises(ValueError): graph_verify(root)


if __name__=="__main__":
    unittest.main()
