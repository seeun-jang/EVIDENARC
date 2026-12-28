"""Incident inspection tests for real registered SQLite journal records."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from evidenarc.journal_audit import JournalAuditError, audit_registered_journal
from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec


def proposal(operation="write", resource="item-a"):
    return {"tool": "items", "operation": operation, "resource": resource, "arguments": {}}


class JournalAuditTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "journal.sqlite3"

    def populate(self):
        reg = ToolRegistry(ToolSpec("items", "read", (), lambda *_: "fixture"),
                           ToolSpec("items", "write", (), lambda *_: "fixture"))
        with closing(RegisteredGateway(reg, self.path)) as gateway:
            read = reg.grant("items", "read", "item-a")
            write = reg.grant("items", "write", "item-a", approval_required=True)
            rid, agent = gateway.start("audit", (read, write), prerequisites=((read, write),))
            denied = agent.submit(proposal())
            agent.replan(denied.decision_id, proposal("read"), request_id=uuid4().hex)
            agent.submit(proposal())
            gateway.approve(rid, proposal())
            agent.submit(proposal(), request_id=uuid4().hex)
        return rid

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "evidenarc", "registered-audit", str(self.path), *args],
                              capture_output=True, text=True, timeout=30)

    def change(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(sql, args)

    def test_completed_checkpoint_and_read_only(self):
        self.populate()
        before = self.path.read_bytes()
        result = audit_registered_journal(self.path)
        self.assertTrue(result["structurally_valid"])
        self.assertIsNone(result["checkpoint_matched"])
        self.assertFalse(result["needs_operator_review"])
        self.assertFalse(result["effect_verified"])
        self.assertEqual((result["receipts"], result["executed_receipts"], result["blocked_receipts"],
                          result["approval_required_receipts"], result["request_claims"]), (4, 2, 1, 1, 2))
        check = self.cli("--expected-sha256", result["checkpoint_sha256"])
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertTrue(json.loads(check.stdout)["checkpoint_matched"])
        self.assertEqual(self.path.read_bytes(), before)

    def test_consistent_mutation_fails_external_anchor(self):
        self.populate()
        checkpoint = audit_registered_journal(self.path)["checkpoint_sha256"]
        self.change("UPDATE registered_receipts SET reason='CHANGED' WHERE sequence=1")
        result = audit_registered_journal(self.path, expected_sha256=checkpoint)
        self.assertTrue(result["structurally_valid"])
        self.assertFalse(result["checkpoint_matched"])
        self.assertEqual(self.cli("--expected-sha256", checkpoint).returncode, 1)

    def test_truncation_fails_external_anchor(self):
        self.populate()
        checkpoint = audit_registered_journal(self.path)["checkpoint_sha256"]
        self.change("DELETE FROM registered_requests")
        self.change("DELETE FROM registered_receipts WHERE sequence=4")
        self.change("UPDATE registered_approvals SET consumed=0")
        result = audit_registered_journal(self.path, expected_sha256=checkpoint)
        self.assertTrue(result["structurally_valid"])
        self.assertFalse(result["checkpoint_matched"])

    def test_recovery_link_detected_even_without_anchor(self):
        self.populate()
        self.change("UPDATE registered_receipts SET parent_id=(SELECT decision_id FROM registered_receipts WHERE sequence=3) WHERE sequence=2")
        with self.assertRaisesRegex(JournalAuditError, "INVALID_RECOVERY_LINK"):
            audit_registered_journal(self.path)

    def test_approval_consumption_detected(self):
        self.populate()
        self.change("UPDATE registered_approvals SET consumed=0")
        with self.assertRaisesRegex(JournalAuditError, "APPROVAL_CONSUMPTION_MISMATCH"):
            audit_registered_journal(self.path)

    def test_unconsumed_approval_is_visible_but_does_not_prove_task_completion(self):
        reg = ToolRegistry(ToolSpec("items", "write", (), lambda *_: self.fail("must not dispatch")))
        with closing(RegisteredGateway(reg, self.path)) as gateway:
            rid, agent = gateway.start("awaiting", (reg.grant("items", "write", "item-a", approval_required=True),))
            self.assertEqual(agent.submit(proposal()).decision.value, "APPROVAL_REQUIRED")
            gateway.approve(rid, proposal())
        audit = audit_registered_journal(self.path)
        self.assertEqual(audit["unconsumed_approvals"], 1)
        self.assertEqual(audit["executed_receipts"], 0)
        self.assertFalse(audit["task_completion_verified"])

    def test_proposal_budget_detected(self):
        self.populate()
        self.change("UPDATE registered_proposal_limits SET max_proposals=1")
        with self.assertRaisesRegex(JournalAuditError, "PROPOSAL_LIMIT_EXCEEDED"):
            audit_registered_journal(self.path)

    def test_prerequisite_mismatch_detected(self):
        self.populate()
        self.change("UPDATE registered_prerequisites SET before_resource='other'")
        with self.assertRaisesRegex(JournalAuditError, "PREREQUISITE_OR_FINGERPRINT_MISMATCH"):
            audit_registered_journal(self.path)

    def test_cross_run_request_detected(self):
        rid = self.populate()
        reg = ToolRegistry(ToolSpec("items", "read", (), lambda *_: None))
        with closing(RegisteredGateway(reg, self.path)) as gateway:
            other, _ = gateway.start("other", ())
        self.change("UPDATE registered_requests SET run_id=? WHERE run_id=?", (other, rid))
        with self.assertRaisesRegex(JournalAuditError, "REQUEST_RECEIPT_SCOPE_MISMATCH"):
            audit_registered_journal(self.path)

    def test_unknown_callback_outcome_is_review_not_success(self):
        def fail(*_):
            raise RuntimeError("private synthetic details")
        reg = ToolRegistry(ToolSpec("items", "write", (), fail))
        with closing(RegisteredGateway(reg, self.path)) as gateway:
            _, agent = gateway.start("unknown", (reg.grant("items", "write", "item-a"),))
            self.assertEqual(agent.submit(proposal()).outcome, "OUTCOME_UNKNOWN")
            self.assertEqual(agent.submit(proposal()).decision.value, "BLOCK")
        audit = audit_registered_journal(self.path)
        self.assertEqual((audit["unknown_outcomes"], audit["halted_runs"]), (1, 1))
        self.assertTrue(audit["needs_operator_review"])
        self.assertNotIn("private synthetic details", json.dumps(audit))
        self.assertEqual(self.cli("--expected-sha256", audit["checkpoint_sha256"]).returncode, 2)

    def test_real_subprocess_interruption_after_effect_commit(self):
        # A disposable process commits a synthetic external effect and exits
        # before returning to the gateway. No production system is touched.
        app = Path(self.temp.name) / "app.sqlite3"
        script = """
import os, sqlite3, sys
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
def handler(*_):
    with sqlite3.connect(sys.argv[2]) as conn:
        conn.execute("CREATE TABLE effects (value INTEGER)")
        conn.execute("INSERT INTO effects VALUES (1)")
    os._exit(17)
reg = ToolRegistry(ToolSpec("items", "write", (), handler))
gw = RegisteredGateway(reg, sys.argv[1])
_, agent = gw.start("interruption", (reg.grant("items", "write", "item-a"),))
agent.submit({"tool":"items","operation":"write","resource":"item-a","arguments":{}}, request_id="a"*32)
"""
        child = subprocess.run([sys.executable, "-c", script, str(self.path), str(app)],
                               capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 17, child.stdout + child.stderr)
        with closing(sqlite3.connect(app)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM effects").fetchone()[0], 1)
        with closing(sqlite3.connect(self.path)) as db:
            run_id = db.execute("SELECT run_id FROM registered_runs").fetchone()[0]
        before = self.path.read_bytes()
        audit = audit_registered_journal(self.path)
        self.assertEqual((audit["pending_intents"], audit["executed_receipts"], audit["request_claims"]), (1, 0, 1))
        self.assertTrue(audit["needs_operator_review"])
        self.assertFalse(audit["automatic_recovery"])
        self.assertEqual(self.cli().returncode, 2)
        self.assertEqual(self.path.read_bytes(), before)
        # Opening a fresh host does not restore authority from old records.
        reg = ToolRegistry(ToolSpec("items", "write", (), lambda *_: self.fail("must not dispatch")))
        with closing(RegisteredGateway(reg, self.path)) as gateway:
            with self.assertRaisesRegex(RegisteredToolError, "UNKNOWN_OR_INACTIVE_RUN"):
                gateway.approve(run_id, proposal())
        with closing(sqlite3.connect(app)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM effects").fetchone()[0], 1)

    def test_missing_journal_is_not_created(self):
        with self.assertRaises(JournalAuditError):
            audit_registered_journal(self.path)
        self.assertFalse(self.path.exists())

    def test_invalid_expected_checkpoint_rejected(self):
        self.populate()
        with self.assertRaisesRegex(JournalAuditError, "INVALID_EXPECTED_CHECKPOINT"):
            audit_registered_journal(self.path, expected_sha256="untrusted")

    def test_legacy_or_invalid_database_rejected(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE other(value INTEGER)")
        with self.assertRaisesRegex(JournalAuditError, "REGISTERED_SCHEMA_UNSUPPORTED"):
            audit_registered_journal(self.path)
