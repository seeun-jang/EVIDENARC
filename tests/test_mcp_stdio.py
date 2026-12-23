"""Real stdio subprocess -> HTTP SDK -> isolated synthetic Gateway checks.

The test driver is scripted protocol traffic, not third-party agent inference.
"""
import importlib.util
import json
import os
from queue import Queue
import secrets
import subprocess
import sys
from threading import Thread
import unittest

from evidenarc.harness import READ_NOTE, READ_NOTE_OTHER
from evidenarc.sdk import OperatorClient
from evidenarc.store import EvidenceStore


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class RealMCPTest(unittest.TestCase):
    def test_stdio_gateway_boundary(self):
        from evidenarc.lab import loopback_server

        store = EvidenceStore()
        token = secrets.token_urlsafe(48)
        proc = None
        messages = Queue()
        serial = 0

        def send(method, params=None, *, notify=False):
            nonlocal serial
            serial += 1
            msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
            if not notify:
                msg["id"] = serial
            proc.stdin.write((json.dumps(msg) + "\n").encode())
            proc.stdin.flush()
            if notify:
                return None
            response = json.loads(messages.get(timeout=15))
            self.assertEqual(response["id"], serial)
            self.assertNotIn(token, json.dumps(response))
            self.assertNotIn(handle.agent_token, json.dumps(response))
            return response

        def call(name, args):
            reply = send("tools/call", {"name": name, "arguments": args})["result"]
            return json.loads(reply["content"][0]["text"]), reply["isError"]

        try:
            with loopback_server(store, token) as port:
                operator = OperatorClient(port, token)
                handle = operator.start("read-note-task")
                keep = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "TMPDIR", "LANG"}
                env = {k: v for k, v in os.environ.items() if k.upper() in keep}
                env.update(EVIDENARC_MCP_PORT=str(port), EVIDENARC_MCP_RUN_ID=handle.run_id,
                           EVIDENARC_MCP_AGENT_TOKEN=handle.agent_token)
                proc = subprocess.Popen([sys.executable, "-m", "evidenarc.mcp_stdio"], env=env,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                reader = Thread(target=lambda: [messages.put(line) for line in iter(proc.stdout.readline, b"")], daemon=True)
                reader.start()
                self.assertEqual(send("tools/list")["error"]["code"], -32000)
                init = send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                            "clientInfo": {"name": "scripted-test-client", "version": "1"}})["result"]
                self.assertEqual(init["protocolVersion"], "2025-11-25")
                send("notifications/initialized", notify=True)
                tools = send("tools/list")["result"]["tools"]
                self.assertEqual({t["name"] for t in tools}, {"propose", "replan"})
                self.assertEqual(send("tools/call", {"name": "approve", "arguments": READ_NOTE})["error"]["code"], -32602)
                send("tools/call", {"name": "propose", "arguments": READ_NOTE}, notify=True)
                self.assertEqual(send("ping")["result"], {})
                self.assertEqual(operator.report(handle.run_id)["receipts"], [])

                blocked, error = call("propose", READ_NOTE_OTHER)
                self.assertFalse(error)
                self.assertEqual(blocked["decision"], "BLOCK")
                self.assertFalse(blocked["executed"])
                recovered, error = call("replan", {"parent_id": blocked["decision_id"], "proposal": READ_NOTE})
                self.assertFalse(error)
                self.assertEqual(recovered["decision"], "ALLOW")
                self.assertTrue(recovered["executed"])
                malformed, error = call("propose", {**READ_NOTE, "approved": True})
                self.assertFalse(error)
                self.assertEqual(malformed["decision"], "BLOCK")
                self.assertFalse(malformed["executed"])
                operator.revoke(handle.run_id)
                revoked, error = call("propose", READ_NOTE)
                self.assertFalse(error)
                self.assertEqual(revoked["decision"], "BLOCK")
                self.assertFalse(revoked["executed"])
                report = operator.report(handle.run_id)
                self.assertEqual([r["decision_id"] for r in report["receipts"]],
                                 [r["decision_id"] for r in (blocked, recovered, malformed, revoked)])
                self.assertEqual(report["receipts"][1]["replan_parent_id"], blocked["decision_id"])
            absent, error = call("propose", READ_NOTE)
            self.assertTrue(error)
            self.assertEqual(absent, {"error": "GATEWAY_UNAVAILABLE_OR_OUTCOME_UNKNOWN", "receipt": None})
        finally:
            if proc is not None:
                proc.stdin.close()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                proc.stdout.close()
                proc.stderr.close()
            store.close()
