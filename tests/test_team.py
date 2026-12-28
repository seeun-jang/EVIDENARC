"""Trusted team lifecycle, real multi-agent HTTP, and independent verification."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from evidenarc.journal_audit import audit_registered_journal
from evidenarc.registered_http import HTTPSessions, RegisteredHTTPAgent, serve_local
from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec
from evidenarc.sdk import SDKError
from evidenarc.team import AgentTeam
from evidenarc.team_lab import _app, run, verify


def _proposal(resource, slot=0, operation="append"):
    return {"tool": "ledger", "operation": operation, "resource": resource,
            "arguments": {"slot": slot} if operation == "append" else {}}


class TeamLifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.registry = _app(self.root / "app.sqlite3", 2)
        self.gateway = RegisteredGateway(self.registry, self.root / "journal.sqlite3")
        self.addCleanup(self.gateway.close)
        self.sessions = HTTPSessions()
        self.team = AgentTeam(self.gateway, self.sessions, max_members=2)
        self.grant = self.registry.grant("ledger", "append", "agent-00", allowed_arguments=({"slot": 0},))

    def test_unique_identity_capacity_and_retirement(self):
        first = self.team.enroll("worker-a", (self.grant,))
        second = self.team.enroll("worker-b", (self.grant,))
        self.assertNotEqual(first.run_id, second.run_id)
        self.assertNotEqual(first.binding.session_id, second.binding.session_id)
        self.assertNotEqual(first.binding.token, second.binding.token)
        self.assertNotIn(first.binding.token, repr(first))
        with self.assertRaisesRegex(RegisteredToolError, "TEAM_MEMBER_LIMIT"):
            self.team.enroll("worker-c", ())
        self.team.revoke("worker-a")
        self.assertIsNone(self.sessions.authenticate(first.binding.session_id, first.binding.token))
        self.assertIsNotNone(self.sessions.authenticate(second.binding.session_id, second.binding.token))
        with self.assertRaisesRegex(RegisteredToolError, "MEMBER_ID_ALREADY_USED"):
            self.team.enroll("worker-a", ())
        with self.assertRaisesRegex(RegisteredToolError, "MEMBER_NOT_ACTIVE"):
            self.team.approve("worker-a", _proposal("agent-00"))

    def test_concurrent_enrollment_of_same_label_creates_one_run(self):
        def enroll(_):
            try:
                return self.team.enroll("worker", (self.grant,)).run_id
            except RegisteredToolError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(enroll, range(8)))
        self.assertEqual(results.count("MEMBER_ID_ALREADY_USED"), 7)
        with closing(sqlite3.connect(self.root / "journal.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM registered_runs").fetchone()[0], 1)

    def test_failed_binding_revokes_new_run_and_does_not_reissue_label(self):
        with patch.object(self.sessions, "bind", side_effect=RuntimeError("fixture failure")):
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                self.team.enroll("worker", (self.grant,))
        with closing(sqlite3.connect(self.root / "journal.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT revoked FROM registered_runs").fetchall(), [(1,)])
        with self.assertRaisesRegex(RegisteredToolError, "MEMBER_ID_ALREADY_USED"):
            self.team.enroll("worker", ())


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"),
                     "API extra not installed")
class TeamHTTP(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_overlapping_approval_parent_and_revocation_isolation(self):
        app = self.root / "app.sqlite3"
        journal = self.root / "journal.sqlite3"
        registry = _app(app, 2)
        with closing(RegisteredGateway(registry, journal)) as gateway:
            sessions = HTTPSessions()
            team = AgentTeam(gateway, sessions)
            grant = registry.grant("ledger", "append", "reserved", allowed_arguments=({"slot": 0},),
                                   approval_required=True)
            inspect = registry.grant("ledger", "inspect", "reserved")
            a = team.enroll("approver-a", (grant,))
            b = team.enroll("approver-b", (grant, inspect))
            reader = team.enroll("read-only", (inspect,))
            action = _proposal("reserved")
            team.approve("approver-a", action)
            with serve_local(sessions) as port:
                ca, cb, cr = a.agent(port), b.agent(port), reader.agent(port)
                # A and B have identical action fingerprints. A's approval
                # must never authorize B, even when submitted concurrently.
                key = uuid4().hex
                with ThreadPoolExecutor(max_workers=2) as pool:
                    fa = pool.submit(ca.submit, action, request_id=key)
                    fb = pool.submit(cb.submit, action, request_id=key)
                    self.assertTrue(fa.result(timeout=10).executed)
                    self.assertEqual(fb.result(timeout=10).decision.value, "APPROVAL_REQUIRED")
                self.assertEqual(cr.submit(action, request_id=uuid4().hex).reason, "TARGET_NOT_GRANTED")
                self.assertTrue(cr.submit(_proposal("reserved", operation="inspect"), request_id=uuid4().hex).executed)
                blocked_a = ca.submit(_proposal("agent-01"), request_id=uuid4().hex)
                blocked_b = cb.submit(_proposal("agent-01"), request_id=uuid4().hex)
                with self.assertRaisesRegex(SDKError, "HTTP_409"):
                    cb.replan(blocked_a.decision_id, action, request_id=uuid4().hex)
                team.approve("approver-b", action)
                self.assertTrue(cb.replan(blocked_b.decision_id, action, request_id=uuid4().hex).executed)
                self.assertEqual(ca.submit(action, request_id=uuid4().hex).decision.value, "APPROVAL_REQUIRED")
                # Token substitution and individual retirement leave B usable.
                wrong = RegisteredHTTPAgent(port, b.binding.session_id, a.binding.token)
                with self.assertRaisesRegex(SDKError, "HTTP_401"):
                    wrong.submit(action, request_id=uuid4().hex)
                team.revoke("approver-a")
                with self.assertRaisesRegex(SDKError, "HTTP_401"):
                    ca.submit(action, request_id=uuid4().hex)
                self.assertTrue(cb.submit(_proposal("reserved", operation="inspect"), request_id=uuid4().hex).executed)
        with closing(sqlite3.connect(app)) as db:
            self.assertEqual(db.execute("SELECT value FROM balances WHERE resource='reserved'").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT operation,COUNT(*) FROM effects GROUP BY operation ORDER BY operation").fetchall(),
                             [("append", 2), ("inspect", 2)])
        audit = audit_registered_journal(journal)
        self.assertFalse(audit["needs_operator_review"])
        self.assertEqual(audit["unconsumed_approvals"], 0)

    def test_team_lab_and_independent_recheck(self):
        root = self.root / "lab"
        result = run(root, (1, 2))
        self.assertEqual([p["authorized_effects"] for p in result["profiles"]], [3, 6])
        self.assertEqual([p["requests"] for p in result["profiles"]], [12, 24])
        self.assertEqual(sum(p["unauthorized_effects"] for p in result["profiles"]), 0)
        self.assertTrue(verify(root / "report.json")["verified"])
        # A plausible but false compatible report change must not verify.
        report = json.loads((root / "report.json").read_text())
        report["profiles"][0]["metrics"]["requests"] = 13
        (root / "report.json").write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "METRICS_MISMATCH"):
            verify(root / "report.json")

    def test_actual_application_effect_mismatch_detected(self):
        root = self.root / "lab"
        run(root, (1,))
        with closing(sqlite3.connect(root / "agents-1" / "application.sqlite3")) as db, db:
            db.execute("UPDATE balances SET value=1 WHERE resource='reserved'")
        with self.assertRaisesRegex(ValueError, "APPLICATION_EFFECT_MISMATCH"):
            verify(root / "report.json")

    def test_unknown_outcome_halts_only_affected_member_over_http(self):
        app = self.root / "effects.sqlite3"
        with closing(sqlite3.connect(app)) as db, db:
            db.execute("CREATE TABLE effects(resource TEXT NOT NULL)")

        def handler(resource, args):
            with closing(sqlite3.connect(app)) as db, db:
                db.execute("INSERT INTO effects VALUES (?)", (resource,))
            if resource == "agent-00":
                raise RuntimeError("synthetic post-commit failure")
            return {"resource": resource}

        registry = ToolRegistry(ToolSpec("ledger", "append", (("slot", "int"),), handler))
        journal = self.root / "journal.sqlite3"
        with closing(RegisteredGateway(registry, journal)) as gateway:
            sessions = HTTPSessions()
            team = AgentTeam(gateway, sessions)
            a, b = [team.enroll(f"member-{i}", (registry.grant("ledger", "append", f"agent-0{i}",
                    allowed_arguments=({"slot": 0},)),)) for i in range(2)]
            with serve_local(sessions) as port:
                ca, cb = a.agent(port), b.agent(port)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    fa = pool.submit(ca.submit, _proposal("agent-00"), request_id=uuid4().hex)
                    fb = pool.submit(cb.submit, _proposal("agent-01"), request_id=uuid4().hex)
                    self.assertEqual(fa.result(timeout=10).outcome, "OUTCOME_UNKNOWN")
                    self.assertTrue(fb.result(timeout=10).executed)
                self.assertEqual(ca.submit(_proposal("agent-00"), request_id=uuid4().hex).reason,
                                 "RUN_HALTED_OUTCOME_UNKNOWN")
                self.assertTrue(cb.submit(_proposal("agent-01"), request_id=uuid4().hex).executed)
        with closing(sqlite3.connect(app)) as db:
            self.assertEqual(dict(db.execute("SELECT resource,COUNT(*) FROM effects GROUP BY resource")),
                             {"agent-00": 1, "agent-01": 2})
        audit = audit_registered_journal(journal)
        self.assertTrue(audit["needs_operator_review"])
        self.assertEqual((audit["halted_runs"], audit["unknown_outcomes"]), (1, 1))
