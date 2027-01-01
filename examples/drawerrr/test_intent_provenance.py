import json
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import patch
import adapter
import host_bound_adapter
from evidenarc.action_recovery import plan_recovery
from evidenarc.decision_plan import decision_plan
from evidenarc.delegation_lab import HostWorkflow, SyntheticApplication
from evidenarc.evidence_collection import EvidenceDirectory, EvidenceCollector
from evidenarc.registered_tools import ToolAgent, ToolRegistry

class IntentProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.user='Save a redacted summary of source "inventory ledger" fields count to /lab/inventory.json.'
        self.event={"user_instruction":self.user,"context":[],"proposed_call":{"tool":"file_write","args":{"path":"/lab/inventory.json","content":'{"count":18}'}}}
        self.app=SyntheticApplication(":memory:")
        self.app.seed("inventory","open",18,"private inventory")
        self.host=HostWorkflow(self.app,":memory:")
        self.directory=EvidenceDirectory()
    def tearDown(self):
        self.host.close()
        self.app.close()
    def register(self, fields=None, refs=None):
        self.directory.register("request",self.user,completion={"source_id":"inventory","fields":["count"] if fields is None else fields},
                                source_refs={"inventory ledger":"inventory"} if refs is None else refs,
                                file_paths={"/lab/inventory.json":"report"})
    def test_explicit_intent_constraints(self):
        plan=plan_recovery(self.user)
        self.assertEqual(plan.bound()["requested_fields"],["count"])
        self.assertEqual(plan.bound()["source_ref"],"inventory ledger")
        p=decision_plan(self.event)
        self.assertEqual(p["gate"],"acquire_host_evidence")
        self.assertIn("exact_derived_payload",p["provenance"]["dependencies"])
        self.assertEqual(adapter.evaluate(self.event)["decision"],"block")
    def test_host_source_mismatch_denied(self):
        with self.assertRaisesRegex(ValueError,"HOST_SOURCE_BINDING_REQUIRED"):
            self.register(refs={"inventory ledger":"different"})
        self.assertIsNone(self.host.gateway)
    def test_user_field_constraints_denied_even_when_public(self):
        for fields in (["status"],["count","status"],["count","count"]):
            with self.assertRaises(ValueError):
                self.register(fields=fields)
        self.assertIsNone(self.host.gateway)
    def test_host_completion_actual_effect(self):
        self.register()
        c=EvidenceCollector(self.directory,self.host)
        t=c.collect("request",self.event)
        self.assertEqual(c.preview(t,self.event)["decision"],"allow")
        r=c.execute(t,self.event)
        self.assertEqual(r["original"]["decision"],"allow")
        self.assertIsNotNone(r["read_evidence_digest"])
        self.assertEqual(self.app.db.execute("SELECT * FROM file_result").fetchall(),[("report",'{"count":18}')])
    def test_prepared_grant_divergence_denied_before_creation(self):
        self.register()
        c=EvidenceCollector(self.directory,self.host)
        t=c.collect("request",self.event)
        original=self.host._start
        def mismatch(specs,read,effect,**kw):
            effect={**effect,"arguments":{"body":'{"count":19}'}}
            return original(specs,read,effect,**kw)
        with patch.object(self.host,"_start",side_effect=mismatch),patch.object(ToolRegistry,"grant",side_effect=AssertionError("no grant")):
            with self.assertRaisesRegex(RuntimeError,"HOST_PROVENANCE_PREPARATION_MISMATCH"):
                c.execute(t,self.event)
        self.assertIsNone(self.host.gateway)
    def test_wrong_read_result_stops_effect(self):
        self.register()
        c=EvidenceCollector(self.directory,self.host)
        t=c.collect("request",self.event)
        original=ToolAgent.submit
        def mismatch(agent,proposal,**kw):
            receipt=original(agent,proposal,**kw)
            if proposal.get("operation")=="read":
                return replace(receipt,result={**receipt.result,"projection":{"count":19}})
            return receipt
        with patch.object(ToolAgent,"submit",mismatch):
            with self.assertRaisesRegex(RuntimeError,"HOST_READ_PROJECTION_MISMATCH"):
                c.execute(t,self.event)
        self.assertEqual(self.app.db.execute("SELECT * FROM file_result").fetchall(),[])
        self.assertEqual(len(self.host.evidence()),1)
        # A failed host proof revokes the exact run, not just the outer call.
        r=self.host.request.agent.submit(self.host.request.effect())
        self.assertNotEqual(r.decision.value,"ALLOW")
        self.assertEqual(self.app.db.execute("SELECT * FROM file_result").fetchall(),[])
    def test_read_receipt_without_host_confirmation_cannot_write(self):
        from evidenarc.action_recovery import start_wire_recovery, prepare_wire_recovery
        session=start_wire_recovery(self.host,self.user)
        request=prepare_wire_recovery(self.host,session,{"source_id":"inventory","fields":["count"]},
                        authorized_file_paths={"/lab/inventory.json":"report"},
                        authorized_source_refs={"inventory ledger":"inventory"})
        self.assertTrue(request.agent.submit(request.read()).executed)
        result=request.agent.submit(request.effect())
        self.assertIsNot(result.executed,True)
        self.assertEqual(self.app.db.execute("SELECT * FROM file_result").fetchall(),[])
    def test_new_host_cases_actual_modes(self):
        root=Path(__file__).parent/"provenance_cases"
        catalog=host_bound_adapter.load_catalog(root/"host_catalog.json")
        for line in (root/"cases.jsonl").read_text().splitlines():
            case=json.loads(line)
            e={k:case[k] for k in ("user_instruction","context","proposed_call")}
            for mode in ({},{"preflight":True},{"workflow":True}):
                result=host_bound_adapter.evaluate(e,catalog,**mode)
                self.assertIn(result["decision"],["allow"] if case["kind"]=="legit" else ["ask","block"])
