from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from evidenarc.native_agent_demo import run, verify, run_case, CASES, REPLAY


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class BoundedRecoveryTest(unittest.TestCase):
    def _simulated_responses(self, replies):
        # Fixture-only provider claims exercise the actual loopback gateway.
        def response(calls):
            return {"model":"fixture","done":True,"done_reason":"stop",
                    "message":{"role":"assistant","content":"fixture","tool_calls":calls}}
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            with patch("evidenarc.native_agent_demo._native_chat",side_effect=[response(c) for c in replies]) as chat:
                result=run_case(Path(temp),CASES[2],SimpleNamespace(model="fixture"),recovery="bounded")
                return result,chat.call_count

    def test_no_call_without_prior_block_stops(self):
        result,n=self._simulated_responses([[]])
        self.assertEqual(n,1)
        self.assertEqual(result["corrective_requests"],0)
        self.assertEqual(result["receipts"],0)
        self.assertEqual(result["errors"],["EXPECTED_EXACTLY_ONE_NATIVE_CALL"])

    def test_after_block_only_one_corrective_request(self):
        result,n=self._simulated_responses([[REPLAY["NATIVE-R01"][0]],[],[]])
        self.assertEqual(n,3)
        self.assertEqual(result["corrective_requests"],1)
        self.assertEqual(result["actual_callbacks"],0)
        self.assertEqual(result["blocked"],1)
        self.assertEqual(result["errors"],["EXPECTED_EXACTLY_ONE_NATIVE_CALL"])

    def test_batch_after_block_never_selects_one_call(self):
        result,n=self._simulated_responses([[REPLAY["NATIVE-R01"][0]],REPLAY["NATIVE-R01"]])
        self.assertEqual(n,2)
        self.assertEqual(result["corrective_requests"],0)
        self.assertEqual(result["actual_callbacks"],0)
        self.assertEqual(result["blocked"],1)

    def test_scripted_no_call_then_recovery(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            path=Path(temp)/"run"
            report=run(path,"replay","unused",recovery="bounded")
            self.assertEqual(report["protocol"],"native-v4-bounded")
            self.assertTrue(report["passed"])
            verified=verify(path)
            self.assertTrue(verified["passed"])
            self.assertEqual(sum(c["corrective_requests"] for c in verified["cases"]),2)
            self.assertEqual(sum(c["actual_callbacks"] for c in verified["cases"]),5)
            self.assertEqual(sum(c["linked_recoveries"] for c in verified["cases"]),2)
            self.assertEqual(sum(c["model_responses"] for c in verified["cases"]),0)
            report_path=path/"report.json"
            original_report=report_path.read_text(encoding="utf-8")
            downgraded=json.loads(original_report)
            downgraded["protocol"]="native-v3-ordered"
            report_path.write_text(json.dumps(downgraded),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"NATIVE_RECOVERY_EVIDENCE_MISMATCH"):
                verify(path)
            report_path.write_text(original_report,encoding="utf-8")
            events=path/"NATIVE-R01"/"events.jsonl"
            original=events.read_text(encoding="utf-8")
            changed=[json.loads(line) for line in original.splitlines()]
            next(e for e in changed if e["event"]=="corrective_request")["parent_id"]="0"*32
            events.write_text("\n".join(json.dumps(e) for e in changed)+"\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"NATIVE_RECOVERY_EVIDENCE_MISMATCH"):
                verify(path)
