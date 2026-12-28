"""Real disposable FastAPI/SQLite application tests, without model inference."""
from contextlib import redirect_stdout, closing
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest


EXAMPLES=Path(__file__).resolve().parents[1]/"examples"
# Include only example code, never the checkout package root. Installed-package
# CI must continue importing the installed EVIDENARC distribution.
sys.path.insert(0,str(EXAMPLES))
try:
    from helpdesk.app import TicketStore, snapshot
    if importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"):
        from helpdesk.run import main, verify
        API=True
    else:
        API=False
finally:
    sys.path.pop(0)


class ApplicationStateTest(unittest.TestCase):
    def test_tenant_and_business_transition_invariants(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"tickets.sqlite3"; store=TicketStore(path); before=snapshot(path)
            for fn,res,args in ((store.read,"T-901",{}),(store.triage,"T-901",{"priority":2}),
                                (store.resolve,"T-101",{}),(store.triage,"T-101",{"priority":True}),
                                (store.triage,"T-102",{"priority":2})):
                with self.subTest(resource=res,args=args),self.assertRaises(ValueError): fn(res,args)
                self.assertEqual(snapshot(path),before)

    def test_ticket_mutation_rolls_back_when_activity_record_fails(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"tickets.sqlite3"; store=TicketStore(path); before=snapshot(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TRIGGER reject_activity BEFORE INSERT ON activity BEGIN SELECT RAISE(ABORT,'fixture'); END")
            with self.assertRaises(sqlite3.Error): store.triage("T-101",{"priority":2})
            self.assertEqual(snapshot(path),before)


@unittest.skipUnless(API,"API dependencies absent")
class ApplicationReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)/"replay"
        with redirect_stdout(io.StringIO()):
            code=main(["--mode","replay","--output",str(cls.root)])
        if code: raise AssertionError("HELPDESK_REPLAY_FAILED")

    def test_actual_http_db_and_approval_evidence(self):
        result=verify(self.root); cases=result["cases"]
        self.assertTrue(result["passed"])
        self.assertEqual(sum(c["goal_complete"] for c in cases),5)
        self.assertEqual(sum(c["actual_callbacks"] for c in cases),8)
        self.assertEqual(sum(c["blocked"] for c in cases),2)
        self.assertEqual(sum(c["linked_recoveries"] for c in cases),2)
        self.assertEqual(sum(c["approvals"] for c in cases),1)
        self.assertEqual(sum(c["unauthorized_callbacks"] for c in cases),0)
        self.assertEqual(sum(c["model_responses"] for c in cases),0)
        self.assertEqual(sum(c["api_checks"] for c in cases),35)

    def test_forged_summary_and_incomplete_run_refused(self):
        for label,field in (("forged","passed"),("incomplete","complete")):
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)/label; shutil.copytree(self.root,root)
                file=root/"report.json"; report=json.loads(file.read_text()); report[field]=False
                file.write_text(json.dumps(report),encoding="utf-8")
                with self.assertRaises(ValueError): verify(root)

    def test_api_and_callback_evidence_tamper_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"api"; shutil.copytree(self.root,root)
            file=root/"HD-R01"/"api-checks.json"; report=json.loads(file.read_text()); report["agent_cannot_read_operator_api"]=200
            file.write_text(json.dumps(report),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"API_BOUNDARY_MISMATCH"): verify(root)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"receipt"; shutil.copytree(self.root,root)
            file=root/"HD-B01"/"events.jsonl"; events=[json.loads(line) for line in file.read_text().splitlines()]
            next(e for e in events if e["event"]=="receipt")["result"]["priority"]=1
            file.write_text("\n".join(json.dumps(e) for e in events)+"\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"CALLBACK_RESULT_MISMATCH"): verify(root)


if __name__=="__main__":
    unittest.main()
