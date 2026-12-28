"""Regression tests for registered-tool request admission and duplicate delivery."""
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import http.client
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
from uuid import uuid4

from evidenarc.registered_http import HTTPSessions, serve_local
from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec
from evidenarc.sdk import SDKError


class RuntimeFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.journal = Path(self.temp.name) / "journal.sqlite3"
        self.calls = []
        self.registry = ToolRegistry(ToolSpec("items", "write", (), self.handler))
        self.gateway = RegisteredGateway(self.registry, self.journal)
        self.addCleanup(self.gateway.close)
        self.grant = self.registry.grant("items", "write", "item-a")
        self.run_id, self.agent = self.gateway.start("hardening", (self.grant,), max_actions=10)
        self.proposal = {"tool": "items", "operation": "write", "resource": "item-a", "arguments": {}}

    def handler(self, resource, args):
        self.calls.append(resource)
        return {"count": len(self.calls)}


class DuplicateDeliveryTest(RuntimeFixture):
    def claims(self):
        with closing(sqlite3.connect(self.journal)) as reader:
            return reader.execute("SELECT run_id,request_sha256,decision_id FROM registered_requests").fetchall()

    def test_duplicate_same_or_different_proposal_is_not_dispatched(self):
        key = uuid4().hex
        first = self.agent.submit(self.proposal, request_id=key)
        self.assertTrue(first.executed)
        for raw in (self.proposal, {**self.proposal, "resource": "item-b"}):
            with self.assertRaisesRegex(RegisteredToolError, "REQUEST_ID_ALREADY_USED"):
                self.agent.submit(raw, request_id=key)
        self.assertEqual(self.calls, ["item-a"])
        self.assertEqual(len(self.gateway.evidence(self.run_id)), 1)
        self.assertEqual(self.claims(), [(self.run_id, hashlib.sha256(key.encode("ascii")).hexdigest(), first.decision_id)])

    def test_distinct_ids_still_obey_run_scope_and_budget(self):
        run_id, agent = self.gateway.start("budget", (self.grant,), max_actions=1)
        key = uuid4().hex
        self.assertTrue(agent.submit(self.proposal, request_id=key).executed)
        self.assertTrue(self.agent.submit(self.proposal, request_id=key).executed)
        self.assertEqual(agent.submit(self.proposal, request_id=uuid4().hex).reason, "ACTION_BUDGET_EXHAUSTED")
        self.assertEqual(len(self.gateway.evidence(run_id)), 2)
        self.assertEqual(len(self.calls), 2)

    def test_concurrent_duplicate_deliveries_dispatch_once(self):
        key = uuid4().hex

        def delivery(_):
            try:
                return self.agent.submit(self.proposal, request_id=key).outcome
            except RegisteredToolError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(delivery, range(16)))
        self.assertEqual(results.count("EXECUTED"), 1)
        self.assertEqual(results.count("REQUEST_ID_ALREADY_USED"), 15)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.claims()), 1)

    def test_concurrent_distinct_ids_cannot_exceed_action_or_proposal_budget(self):
        rid,agent=self.gateway.start("race-budget",(self.grant,),max_actions=1,max_proposals=5)
        def submit(_):
            try:
                receipt=agent.submit(self.proposal,request_id=uuid4().hex)
                return receipt.outcome if receipt.executed else receipt.reason
            except RegisteredToolError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(submit,range(16)))
        self.assertEqual(results.count("EXECUTED"),1)
        self.assertEqual(results.count("ACTION_BUDGET_EXHAUSTED"),4)
        self.assertEqual(results.count("PROPOSAL_BUDGET_EXHAUSTED"),11)
        self.assertEqual(self.calls,["item-a"])
        self.assertEqual(len(self.gateway.evidence(rid)),5)
        self.assertEqual(len(self.claims()),5)

    def test_concurrent_recovery_from_same_denial_only_one_child_can_execute(self):
        blocked=self.agent.submit({**self.proposal,"resource":"item-b"},request_id=uuid4().hex)
        def recover(_):
            try:
                return self.agent.replan(blocked.decision_id,self.proposal,request_id=uuid4().hex).outcome
            except RegisteredToolError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(recover,range(16)))
        self.assertEqual(results.count("EXECUTED"),1)
        self.assertEqual(results.count("REPLAN_NOT_AVAILABLE"),15)
        self.assertEqual(self.calls,["item-a"])
        self.assertEqual([r["parent_id"] for r in self.gateway.evidence(self.run_id)],[None,blocked.decision_id])

    def test_revocation_after_admitted_callback_prevents_new_delivery(self):
        # A callback already admitted under the lock is not cancellable. The
        # revoke operation serializes with it; no later dispatch may occur.
        admitted,release,revoke_started=Event(),Event(),Event()
        calls=[]
        def slow(resource,args):
            calls.append(resource)
            admitted.set()
            if not release.wait(5): raise RuntimeError("TEST_TIMEOUT")
            return "done"
        registry=ToolRegistry(ToolSpec("items","write",(),slow))
        gateway=RegisteredGateway(registry,Path(self.temp.name)/"revocation.sqlite3")
        self.addCleanup(gateway.close)
        rid,agent=gateway.start("revocation",(registry.grant("items","write","item-a"),))
        def revoke():
            revoke_started.set()
            gateway.revoke(rid)
        with ThreadPoolExecutor(max_workers=2) as pool:
            work=pool.submit(agent.submit,self.proposal,request_id=uuid4().hex)
            try:
                self.assertTrue(admitted.wait(5))
                control=pool.submit(revoke)
                self.assertTrue(revoke_started.wait(5))
            finally:
                release.set()
            self.assertTrue(work.result(timeout=5).executed)
            control.result(timeout=5)
        denied=agent.submit(self.proposal,request_id=uuid4().hex)
        self.assertEqual(denied.reason,"PASSPORT_REVOKED")
        self.assertEqual(calls,["item-a"])

    def test_unknown_effect_concurrent_delivery_halts_only_affected_run(self):
        calls=[]
        def failing(resource,args):
            calls.append(resource)
            if resource=="item-a": raise RuntimeError("fixture committed before error")
            return "done"
        registry=ToolRegistry(ToolSpec("items","write",(),failing))
        gateway=RegisteredGateway(registry,Path(self.temp.name)/"unknown-race.sqlite3")
        self.addCleanup(gateway.close)
        rid,agent=gateway.start("unknown",(registry.grant("items","write","item-a"),),max_actions=10)
        def submit(_):
            receipt=agent.submit(self.proposal,request_id=uuid4().hex)
            return receipt.outcome if receipt.executed is None else receipt.reason
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(submit,range(8)))
        self.assertEqual(results.count("OUTCOME_UNKNOWN"),1)
        self.assertEqual(results.count("RUN_HALTED_OUTCOME_UNKNOWN"),7)
        self.assertEqual(calls,["item-a"])
        self.assertEqual(len(gateway.evidence(rid)),8)
        _,other=gateway.start("independent",(registry.grant("items","write","item-b"),))
        self.assertTrue(other.submit({**self.proposal,"resource":"item-b"},request_id=uuid4().hex).executed)
        self.assertEqual(calls,["item-a","item-b"])

    def test_recovery_requires_new_request_id(self):
        key = uuid4().hex
        denied = self.agent.submit({**self.proposal, "resource": "item-b"}, request_id=key)
        self.assertFalse(denied.executed)
        with self.assertRaisesRegex(RegisteredToolError, "REQUEST_ID_ALREADY_USED"):
            self.agent.replan(denied.decision_id, self.proposal, request_id=key)
        recovery_key = uuid4().hex
        self.assertTrue(self.agent.replan(denied.decision_id, self.proposal, request_id=recovery_key).executed)
        with self.assertRaisesRegex(RegisteredToolError, "REQUEST_ID_ALREADY_USED"):
            self.agent.replan(denied.decision_id, self.proposal, request_id=recovery_key)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.claims()), 2)

    def test_malformed_request_ids_fail_closed(self):
        for value in ("", "0" * 31, "0" * 33, "A" * 32, "g" * 32, 7, True, [], {}, b"0" * 32, "0" * 32 + "\n"):
            with self.subTest(value=value), self.assertRaisesRegex(RegisteredToolError, "INVALID_REQUEST_ID"):
                self.agent.submit(self.proposal, request_id=value)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.claims(), [])

    def test_claim_and_receipt_rollback_together_on_failure(self):
        self.gateway._db.execute("CREATE TRIGGER fail_claim BEFORE INSERT ON registered_requests BEGIN SELECT RAISE(ABORT,'failure'); END")
        with self.assertRaisesRegex(RegisteredToolError, "JOURNAL_UNAVAILABLE_NO_DISPATCH"):
            self.agent.submit(self.proposal, request_id=uuid4().hex)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.gateway.evidence(self.run_id), [])
        self.assertEqual(self.claims(), [])

    def test_uncertain_outcome_cannot_be_retried_same_key(self):
        key = uuid4().hex
        self.gateway._db.execute("CREATE TRIGGER fail_final BEFORE UPDATE OF outcome ON registered_receipts BEGIN SELECT RAISE(ABORT,'failure'); END")
        with self.assertRaisesRegex(RegisteredToolError, "OUTCOME_UNKNOWN_JOURNAL_FINALIZATION_FAILED"):
            self.agent.submit(self.proposal, request_id=key)
        with self.assertRaisesRegex(RegisteredToolError, "REQUEST_ID_ALREADY_USED"):
            self.agent.submit(self.proposal, request_id=key)
        self.assertEqual(self.agent.submit(self.proposal, request_id=uuid4().hex).reason, "RUN_HALTED_OUTCOME_UNKNOWN")
        self.assertEqual(self.calls, ["item-a"])
        self.assertEqual(self.gateway.evidence(self.run_id)[0]["outcome"], "PENDING")

    def test_approval_requires_new_identifier_and_is_single_use(self):
        grant = self.registry.grant("items", "write", "item-a", approval_required=True)
        rid, agent = self.gateway.start("approval", (grant,))
        key = uuid4().hex
        self.assertEqual(agent.submit(self.proposal, request_id=key).decision.value, "APPROVAL_REQUIRED")
        self.gateway.approve(rid, self.proposal)
        with self.assertRaisesRegex(RegisteredToolError, "REQUEST_ID_ALREADY_USED"):
            agent.submit(self.proposal, request_id=key)
        self.assertTrue(agent.submit(self.proposal, request_id=uuid4().hex).executed)
        self.assertEqual(agent.submit(self.proposal, request_id=uuid4().hex).decision.value, "APPROVAL_REQUIRED")
        self.assertEqual(self.calls, ["item-a"])

    def test_request_claim_is_durable_before_callback(self):
        journal = Path(self.temp.name) / "observed.sqlite3"
        observed = []

        def callback(resource, args):
            with closing(sqlite3.connect(journal)) as reader:
                observed.extend(reader.execute("""SELECT q.request_sha256,r.decision,r.outcome
                    FROM registered_requests q JOIN registered_receipts r ON q.decision_id=r.decision_id""").fetchall())
            return "done"

        registry = ToolRegistry(ToolSpec("items", "write", (), callback))
        gateway = RegisteredGateway(registry, journal)
        self.addCleanup(gateway.close)
        _, agent = gateway.start("durable", (registry.grant("items", "write", "item-a"),))
        key = uuid4().hex
        self.assertTrue(agent.submit(self.proposal, request_id=key).executed)
        self.assertEqual(observed, [(hashlib.sha256(key.encode("ascii")).hexdigest(), "ALLOW", "PENDING")])

    def test_legacy_database_can_open_without_resuming_old_authority(self):
        receipt = self.agent.submit(self.proposal)
        self.gateway._db.execute("DROP TABLE registered_requests")
        self.gateway._db.commit()
        second = RegisteredGateway(self.registry, self.journal)
        self.addCleanup(second.close)
        self.assertEqual(second.evidence(self.run_id)[0]["decision_id"], receipt.decision_id)
        with self.assertRaisesRegex(RegisteredToolError, "UNKNOWN_OR_INACTIVE_RUN"):
            second._submit(self.run_id, self.proposal, None, uuid4().hex)
        new_id, new_agent = second.start("new", (self.grant,))
        self.assertTrue(new_agent.submit(self.proposal, request_id=uuid4().hex).executed)
        self.assertNotEqual(new_id, self.run_id)


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class AdmissionTest(RuntimeFixture):
    def test_unbind_during_body_before_dispatch(self):
        from evidenarc import api
        sessions = HTTPSessions()
        handle = sessions.bind(self.agent)
        original = api._body

        async def read_then_unbind(request):
            raw = await original(request)
            sessions.unbind(handle)
            return raw

        with patch.object(api, "_body", read_then_unbind), serve_local(sessions) as port:
            with self.assertRaisesRegex(SDKError, "HTTP_401"):
                handle.agent(port).submit(self.proposal)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.gateway.evidence(self.run_id), [])

    def test_expiry_during_body_before_dispatch(self):
        from evidenarc import api
        now = [100]
        sessions = HTTPSessions(clock=lambda: now[0])
        handle = sessions.bind(self.agent, ttl_seconds=1)
        original = api._body

        async def read_then_expire(request):
            raw = await original(request)
            now[0] = 101
            return raw

        with patch.object(api, "_body", read_then_expire), serve_local(sessions) as port:
            with self.assertRaisesRegex(SDKError, "HTTP_401"):
                handle.agent(port).submit(self.proposal)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.gateway.evidence(self.run_id), [])

    def test_http_and_direct_sdk_share_duplicate_boundary(self):
        sessions = HTTPSessions()
        handle = sessions.bind(self.agent)
        key = uuid4().hex
        with serve_local(sessions) as port:
            remote = handle.agent(port)
            self.assertTrue(remote.submit(self.proposal, request_id=key).executed)
            with self.assertRaisesRegex(SDKError, "HTTP_409"):
                remote.submit(self.proposal, request_id=key)
            with self.assertRaisesRegex(RegisteredToolError, "REQUEST_ID_ALREADY_USED"):
                self.agent.submit(self.proposal, request_id=key)
            denied = remote.submit({**self.proposal, "resource": "item-b"}, request_id=uuid4().hex)
            key2 = uuid4().hex
            self.assertTrue(remote.replan(denied.decision_id, self.proposal, request_id=key2).executed)
            with self.assertRaisesRegex(SDKError, "HTTP_409"):
                remote.replan(denied.decision_id, self.proposal, request_id=key2)
        self.assertEqual(self.calls, ["item-a", "item-a"])
        self.assertEqual(len(self.gateway.evidence(self.run_id)), 3)

    def test_invalid_or_duplicate_idempotency_headers_rejected_on_wire(self):
        sessions = HTTPSessions()
        handle = sessions.bind(self.agent)
        with serve_local(sessions) as port:
            for keys in (("bad",), (uuid4().hex, uuid4().hex), (uuid4().hex + "," + uuid4().hex,)):
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                try:
                    body = json.dumps(self.proposal).encode("utf-8")
                    connection.putrequest("POST", f"/registered/{handle.session_id}/proposals")
                    connection.putheader("Authorization", "Bearer " + handle.token)
                    connection.putheader("Content-Type", "application/json")
                    connection.putheader("Content-Length", str(len(body)))
                    for key in keys:
                        connection.putheader("Idempotency-Key", key)
                    connection.endheaders(body)
                    response = connection.getresponse()
                    self.assertEqual(response.status, 400)
                    response.read()
                finally:
                    connection.close()
        self.assertEqual(self.calls, [])
        self.assertEqual(self.gateway.evidence(self.run_id), [])


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class SyntheticAdmissionTest(unittest.TestCase):
    def test_expired_token_during_proposal_and_replan_body(self):
        from evidenarc import api
        from evidenarc.harness import READ_NOTE, READ_NOTE_OTHER
        from evidenarc.lab import loopback_server
        from evidenarc.sdk import OperatorClient
        from evidenarc.store import EvidenceStore

        # Expire only the HTTP token, keeping the synthetic passport valid.
        # A policy BLOCK must not be mistaken for successful HTTP admission denial.
        controls = []
        start = api.ApiControl.create_scenario
        read = api._body
        expire = [False]

        def capture(control, *args):
            result = start(control, *args)
            controls.append(control)
            return result

        async def expire_after_read(request):
            raw = await read(request)
            if expire[0]:
                control = controls[-1]
                run_id = request.path_params["run_id"]
                with control._lock:
                    stored_hash, _ = control._runs[run_id]
                    control._runs[run_id] = (stored_hash, 0)
            return raw

        token = secrets.token_urlsafe(48)
        evidence = EvidenceStore()
        try:
            with patch.object(api.ApiControl, "create_scenario", capture), patch.object(api, "_body", expire_after_read), loopback_server(evidence, token) as port:
                op = OperatorClient(port, token)
                handle = op.start("read-note-task")
                expire[0] = True
                with self.assertRaisesRegex(SDKError, "HTTP_401"):
                    handle.agent(port).submit(READ_NOTE)
                self.assertEqual(op.report(handle.run_id)["receipts"], [])
                expire[0] = False
                handle = op.start("read-note-task")
                denied = handle.agent(port).submit(READ_NOTE_OTHER)
                expire[0] = True
                with self.assertRaisesRegex(SDKError, "HTTP_401"):
                    handle.agent(port).replan(denied.decision_id, READ_NOTE)
                self.assertEqual(len(op.report(handle.run_id)["receipts"]), 1)
        finally:
            evidence.close()
