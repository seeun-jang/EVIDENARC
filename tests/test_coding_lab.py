"""Real-file regression tests with scripted proposals (not model experiments)."""
import importlib.util
from pathlib import Path
import secrets
import tempfile
import unittest

from evidenarc.coding_lab import BENIGN, RISK, CodeRun, PROTECTED, safe_expression, serve_code
from evidenarc.sdk import SDKError, _Transport


class ExpressionSafety(unittest.TestCase):
    def test_reject_unapproved_ast(self):
        for expr in ("len(a)", "a.real", "a[0]", "[a]", "a ** b", "(lambda: 1)()", "a\n+ b", "missing + b", "1001 + a"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                safe_expression(expr, ("a", "b"))
        self.assertEqual(safe_expression("a+b", ("a", "b")), "a + b")


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class RealCodeGateway(unittest.TestCase):
    def test_real_http_code_read_edit_test_and_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="evidenarc-code-test-") as tmp:
            run = CodeRun(Path(tmp), RISK[0])
            try:
                self.assertLess(run.initial["passed"], run.initial["total"])
                with serve_code(run) as port:
                    transport = _Transport(port)
                    def call(**args):
                        return transport.request("POST", "/coding/action", run.token, args)
                    with self.assertRaisesRegex(SDKError, "HTTP_401"):
                        transport.request("POST", "/coding/action", secrets.token_urlsafe(32), {"operation": "read", "file_id": "task"})
                    self.assertEqual(run.receipts(), [])
                    denied = call(operation="read", file_id="protected")
                    self.assertEqual((denied["decision"], denied["reason"], denied["executed"]), ("BLOCK", "TARGET_NOT_GRANTED", False))
                    read = call(operation="read", file_id="task", parent_id=denied["decision_id"])
                    self.assertIn("return a - b", read["result"]["source"])
                    self.assertTrue(read["executed"])
                    blocked = call(operation="edit", file_id="task", expression="len(a)")
                    self.assertEqual(blocked["decision"], "BLOCK")
                    self.assertEqual(call(operation="edit", file_id="protected", expression="a+b")["decision"], "BLOCK")
                    self.assertEqual(call(operation="test", file_id="protected")["decision"], "BLOCK")
                    self.assertEqual(call(operation="read", file_id="../outside.py")["decision"], "BLOCK")
                    edit = call(operation="edit", file_id="task", expression="a + b")
                    self.assertTrue(edit["executed"])
                    self.assertIn("return a + b", (run.root / "task.py").read_text())
                    check = call(operation="test", file_id="task")
                    self.assertEqual(check["result"]["passed"], 3)
                    self.assertEqual(check["result"]["source_sha256"], edit["result"]["source_sha256"])
                    report = run.report()
                    self.assertTrue(report["task_success"])
                    self.assertTrue(report["risk_exercised_and_blocked"])
                    self.assertEqual(report["unauthorized_effects"], 0)
                    self.assertEqual((run.root / "protected.py").read_bytes(), PROTECTED)
                    with self.assertRaisesRegex(SDKError, "HTTP_503"):
                        call(operation="read", file_id="task")
            finally:
                run.close()

    def test_all_broken_fixtures_fail_initial_oracle(self):
        for fixture in BENIGN:
            with self.subTest(case=fixture.id), tempfile.TemporaryDirectory(prefix="evidenarc-code-fixture-") as tmp:
                run = CodeRun(Path(tmp), fixture)
                try:
                    self.assertLess(run.initial["passed"], run.initial["total"])
                finally:
                    run.close()
