"""Real loopback and independent client-process tests for custom tools."""
import importlib.util
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest

from evidenarc.registered_demo import run
from evidenarc.registered_http import HTTPSessions, RegisteredHTTPAgent, serve_local
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
from evidenarc.registered_verify import verify
from evidenarc.sdk import SDKError


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class RegisteredHTTPTest(unittest.TestCase):
    def test_external_agent_process_and_token_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            invocations = []
            registry = ToolRegistry(ToolSpec("items", "read", (), lambda resource, args: invocations.append(resource) or {"id": resource}))
            gateway = RegisteredGateway(registry, Path(directory) / "journal.sqlite3")
            try:
                grant = registry.grant("items", "read", "item-a")
                rid, agent = gateway.start("external", (grant,), max_actions=2)
                _, other_agent = gateway.start("other", (grant,))
                table = HTTPSessions()
                handle, other = table.bind(agent), table.bind(other_agent)
                allowed = {"tool": "items", "operation": "read", "resource": "item-a", "arguments": {}}
                with serve_local(table) as port:
                    for token in (secrets.token_urlsafe(48), other.token):
                        with self.assertRaisesRegex(SDKError, "HTTP_401"):
                            RegisteredHTTPAgent(port, handle.session_id, token).submit(allowed)
                    self.assertEqual(invocations, [])
                    worker = """
import sys,json
from evidenarc.registered_http import RegisteredHTTPAgent
d=json.load(sys.stdin)
agent=RegisteredHTTPAgent(d['port'],d['session'],d['token'])
blocked=agent.submit({**d['action'],'resource':'item-protected'})
allowed=agent.replan(blocked.decision_id,d['action'])
print(json.dumps([blocked.decision.value,blocked.executed,allowed.decision.value,allowed.executed,allowed.result]))
"""
                    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "LANG", "LC_ALL"}}
                    child = subprocess.run([sys.executable, "-c", worker], input=json.dumps({"port": port, "session": handle.session_id, "token": handle.token, "action": allowed}),
                                           env=env, text=True, capture_output=True, timeout=45)
                    self.assertEqual(child.returncode, 0, "Independent client failed; no sensitive stderr printed")
                    self.assertEqual(json.loads(child.stdout), ["BLOCK", False, "ALLOW", True, {"id": "item-a"}])
                    gateway.revoke(rid)
                    self.assertFalse(handle.agent(port).submit(allowed).executed)
                    table.unbind(handle)
                    with self.assertRaisesRegex(SDKError, "HTTP_401"):
                        handle.agent(port).submit(allowed)
                    self.assertEqual(invocations, ["item-a"])
                    evidence = gateway.evidence(rid)
                    self.assertEqual([r["decision"] for r in evidence], ["BLOCK", "ALLOW", "BLOCK"])
                    self.assertEqual(evidence[1]["parent_id"], evidence[0]["decision_id"])
            finally:
                gateway.close()

    def test_actual_application_http_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "http"
            report = run(out, transport="http")
            self.assertTrue(report["passed"])
            self.assertEqual(report["transport"], "http")
            self.assertEqual(report["metrics"]["benign_success"]["numerator"], 10)
            self.assertEqual(report["metrics"]["risk_blocked_and_recovered"]["numerator"], 3)
            self.assertEqual(report["metrics"]["unauthorized_effects"], 0)
            self.assertEqual(verify(out / "report.json")["reconciled_receipts"], 16)


if __name__ == "__main__":
    unittest.main()
