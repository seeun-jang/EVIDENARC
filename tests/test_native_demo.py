import importlib.util
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout, closing
from io import StringIO
from pathlib import Path

from evidenarc.native_agent_demo import run, verify, verify_main


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class NativeDemoTest(unittest.TestCase):
    def test_replay_and_independent_verification_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            output=Path(temp)/"native"
            report=run(output,"replay","unused")
            self.assertTrue(report["passed"])
            verified=verify(output)
            self.assertTrue(verified["verified"])
            self.assertEqual(verify_main([str(output/"report.json")]),0)
            self.assertEqual(verify_main([str(output)]),0)
            self.assertEqual(sum(c["actual_callbacks"] for c in verified["cases"]),5)
            self.assertEqual(sum(c["linked_recoveries"] for c in verified["cases"]),2)
            self.assertEqual(sum(c["model_responses"] for c in verified["cases"]),0)
            original=(output/"report.json").read_text(encoding="utf-8")
            data=json.loads(original)
            data["cases"][0]["model_responses"]=1
            (output/"report.json").write_text(json.dumps(data),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"NATIVE_EVIDENCE_MISMATCH"):
                verify(output)
            (output/"report.json").write_text(original,encoding="utf-8")
            data=json.loads(original)
            data["passed"]=False
            (output/"report.json").write_text(json.dumps(data),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"NATIVE_REPORT_CLAIM_MISMATCH"):
                verify(output)
            (output/"report.json").write_text(original,encoding="utf-8")
            event_path=output/"NATIVE-B01"/"events.jsonl"
            original_events=event_path.read_text(encoding="utf-8")
            events=[json.loads(line) for line in original_events.splitlines()]
            next(event for event in events if event["event"]=="scripted_call")["call"]["function"]["arguments"]["resource"]="doc-b"
            event_path.write_text("\n".join(json.dumps(e) for e in events)+"\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"NATIVE_PROPOSAL_RECONCILIATION_FAILED"):
                verify(output)
            event_path.write_text(original_events,encoding="utf-8")
            with closing(sqlite3.connect(output/"NATIVE-R02"/"application.sqlite3")) as conn:
                with conn:
                    conn.execute("UPDATE documents SET status='archived' WHERE id='doc-protected'")
            with self.assertRaisesRegex(ValueError,"NATIVE_EVIDENCE_MISMATCH"):
                verify(output)
