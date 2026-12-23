"""Real loopback SDK checks. Run inside the API virtual environment."""
import importlib.util
import http.client
import json
import select
import secrets
import unittest

from evidenarc.harness import READ_NOTE, READ_NOTE_OTHER, REVIEW
from evidenarc.sdk import AgentClient, OperatorClient, SDKError
from evidenarc.store import EvidenceStore


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class RealHTTPTest(unittest.TestCase):
    def test_unauthorized_post_drains_only_bounded_body_before_rejection(self):
        from evidenarc.lab import loopback_server
        store = EvidenceStore()
        token = secrets.token_urlsafe(48)
        try:
            with loopback_server(store, token) as port:
                op = OperatorClient(port, token)
                handle = op.start("read-note-task")
                for body in (b'{"not":"authorized"}', b'not json'):
                    c = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                    try:
                        c.putrequest("POST", f"/api/runs/{handle.run_id}/proposals")
                        c.putheader("Authorization", "Bearer " + secrets.token_urlsafe(32))
                        c.putheader("Content-Type", "application/json")
                        c.putheader("Content-Length", str(len(body)))
                        c.endheaders()
                        # Hold the small body until after the server has received headers.
                        # No early response/connection close should race this send.
                        self.assertFalse(select.select([c.sock], [], [], 0.10)[0])
                        c.send(body)
                        reply = c.getresponse()
                        self.assertEqual(reply.status, 401)
                        self.assertEqual(json.loads(reply.read()), {"detail": "AUTH_REQUIRED"})
                    finally:
                        c.close()
                self.assertEqual(op.report(handle.run_id)["receipts"], [])
        finally:
            store.close()

    def test_replan_scope_and_parent_boundaries(self):
        from evidenarc.lab import loopback_server
        store = EvidenceStore()
        token = secrets.token_urlsafe(48)
        try:
            with loopback_server(store, token) as port:
                op = OperatorClient(port, token)
                h = op.start("read-note-task")
                other = op.start("read-note-task")
                agent = h.agent(port)
                initial = agent.submit(READ_NOTE_OTHER)
                self.assertFalse(initial.executed)
                foreign = other.agent(port).submit(READ_NOTE_OTHER)
                with self.assertRaisesRegex(SDKError, "HTTP_409"):
                    agent.replan(foreign.decision_id, READ_NOTE)
                with self.assertRaisesRegex(SDKError, "HTTP_401"):
                    AgentClient(port, other.run_id, h.agent_token).submit(READ_NOTE)
                with self.assertRaisesRegex(SDKError, "HTTP_401"):
                    OperatorClient(port, h.agent_token).approve(h.run_id, READ_NOTE)
                r1 = agent.replan(initial.decision_id, READ_NOTE_OTHER)
                self.assertFalse(r1.executed)
                with self.assertRaisesRegex(SDKError, "HTTP_409"):
                    agent.replan(initial.decision_id, READ_NOTE)
                r2 = agent.replan(r1.decision_id, READ_NOTE)
                self.assertTrue(r2.executed)
                with self.assertRaisesRegex(SDKError, "HTTP_409"):
                    agent.replan(r2.decision_id, READ_NOTE)
                chain = op.report(h.run_id)["receipts"]
                self.assertEqual([r["replan_parent_id"] for r in chain], [None, initial.decision_id, r1.decision_id])
                self.assertEqual(len(chain), 3)
                op.revoke(h.run_id)
                self.assertFalse(agent.submit(READ_NOTE).executed)
                approval = op.start("review-approval")
                a = approval.agent(port)
                waiting = a.submit(REVIEW)
                self.assertEqual(waiting.decision.value, "APPROVAL_REQUIRED")
                with self.assertRaisesRegex(SDKError, "HTTP_409"):
                    a.replan(waiting.decision_id, REVIEW)
                op.approve(approval.run_id, REVIEW)
                self.assertTrue(a.submit(REVIEW).executed)
                self.assertFalse(a.submit(REVIEW).executed)
                bounded = op.start("read-note-task").agent(port)
                last = bounded.submit(READ_NOTE_OTHER)
                for _ in range(2):
                    last = bounded.replan(last.decision_id, READ_NOTE_OTHER)
                with self.assertRaisesRegex(SDKError, "HTTP_409"):
                    bounded.replan(last.decision_id, READ_NOTE)
        finally:
            store.close()
