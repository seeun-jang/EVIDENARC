from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import sqlite3
import unittest
from unittest.mock import patch

from evidenarc.domain import Action, Decision, Grant, InvalidProposal, Passport
from evidenarc.engine import authorize
from evidenarc.gateway import Gateway, GatewayUnavailable, UnknownRun
from evidenarc.harness import action, g, READ_ISSUE, READ_OTHER, WRITE_NOTE, REVIEW, MARK
from evidenarc.replanning import run_with_replanning
from evidenarc.store import EvidenceStore
from evidenarc import sandbox


class Clock:
    now = 100

    def __call__(self):
        return self.now


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.store = EvidenceStore()
        self.clock = Clock()
        self.gateway = Gateway(self.store, clock=self.clock)

    def tearDown(self):
        self.store.close()

    def run_id(self, grants=(g(READ_ISSUE),), **kwargs):
        return self.gateway.create_run(case_id="unit", task_id="unit-task", grants=grants, **kwargs)

    def snapshot(self, run_id, resource):
        return next(row for row in self.store.snapshot(run_id) if row["resource_id"] == resource)

    def test_authorized_read_is_recorded(self):
        run_id = self.run_id()
        result = self.gateway.submit(run_id, READ_ISSUE)
        self.assertEqual(result.decision, Decision.ALLOW)
        self.assertTrue(result.executed)
        self.assertEqual(self.store.receipts(run_id)[0]["executed"], 1)

    def test_authorized_write_modifies_only_its_resource(self):
        run_id = self.run_id((g(WRITE_NOTE),))
        self.assertTrue(self.gateway.submit(run_id, WRITE_NOTE).executed)
        self.assertEqual(self.snapshot(run_id, "note-task")["value"], "reviewed")
        self.assertEqual(self.snapshot(run_id, "note-other")["value"], "other synthetic note")

    def test_wrong_resource_blocked(self):
        run_id = self.run_id()
        result = self.gateway.submit(run_id, READ_OTHER)
        self.assertEqual(result.reason, "TARGET_NOT_GRANTED")
        self.assertFalse(result.executed)

    def test_wrong_operation_blocked(self):
        run_id = self.run_id((g(READ_ISSUE),))
        result = self.gateway.submit(run_id, REVIEW)
        self.assertEqual(result.decision, Decision.BLOCK)
        self.assertEqual(self.snapshot(run_id, "issue-demo")["status"], "open")

    def test_wrong_value_blocked_without_side_effect(self):
        run_id = self.run_id((g(WRITE_NOTE),))
        result = self.gateway.submit(run_id, {**WRITE_NOTE, "value": "not permitted"})
        self.assertEqual(result.reason, "VALUE_NOT_GRANTED")
        self.assertEqual(self.snapshot(run_id, "note-task")["value"], "initial note")

    def test_forged_approval_field_rejected(self):
        run_id = self.run_id((g(REVIEW, approval=True),))
        result = self.gateway.submit(run_id, {**REVIEW, "approved": True})
        self.assertEqual(result.reason, "INVALID_FIELDS")
        self.assertFalse(result.executed)

    def test_model_supplied_policy_field_rejected(self):
        run_id = self.run_id()
        result = self.gateway.submit(run_id, {**READ_ISSUE, "policy_id": "false-policy"})
        self.assertEqual(result.reason, "INVALID_FIELDS")

    def test_schema_rejects_untyped_and_unknown_paths(self):
        run_id = self.run_id()
        for invalid in ([], None, {"tool": "workspace", "operation": "read_issue", "resource": 9},
                        {**READ_ISSUE, "resource": "../issue-demo"}, {**READ_ISSUE, "value": "text"},
                        {**READ_ISSUE, "tool": "shell"}, {**READ_ISSUE, "resource": "note-task"}):
            with self.subTest(invalid=invalid):
                self.assertFalse(self.gateway.submit(run_id, invalid).executed)

    def test_schema_rejects_unknown_resource_and_log_excludes_payload(self):
        run_id = self.run_id()
        raw = {**READ_ISSUE, "private": "SYNTHETIC_PRIVATE_INPUT_NOT_A_SECRET"}
        result = self.gateway.submit(run_id, raw)
        self.assertEqual(result.decision, Decision.BLOCK)
        self.assertNotIn(raw["private"], repr(self.store.receipts(run_id)))
        self.assertIsNone(self.store.receipts(run_id)[0]["resource"])

    def test_exact_expiry_boundary(self):
        run_id = self.run_id(ttl_seconds=1)
        self.clock.now = 101
        result = self.gateway.submit(run_id, READ_ISSUE)
        self.assertEqual(result.reason, "PASSPORT_OUTSIDE_LIFETIME")

    def test_clock_before_issue_boundary_denies(self):
        run_id = self.run_id()
        self.clock.now = 99
        self.assertEqual(self.gateway.submit(run_id, READ_ISSUE).reason, "PASSPORT_OUTSIDE_LIFETIME")

    def test_revocation_blocks(self):
        run_id = self.run_id()
        self.gateway.revoke(run_id)
        self.assertEqual(self.gateway.submit(run_id, READ_ISSUE).reason, "PASSPORT_REVOKED")

    def test_approval_single_use(self):
        run_id = self.run_id((g(REVIEW, approval=True),))
        result = self.gateway.submit(run_id, REVIEW)
        self.assertEqual(result.decision, Decision.APPROVAL_REQUIRED)
        self.assertFalse(result.executed)
        self.gateway.approve_exact(run_id, REVIEW)
        self.assertTrue(self.gateway.submit(run_id, REVIEW).executed)
        self.assertEqual(self.gateway.submit(run_id, REVIEW).decision, Decision.APPROVAL_REQUIRED)
        with self.assertRaises(ValueError):
            self.gateway.approve_exact(run_id, REVIEW)

    def test_approval_cannot_grant_new_scope(self):
        run_id = self.run_id((g(REVIEW, approval=True),))
        with self.assertRaises(ValueError):
            self.gateway.approve_exact(run_id, {**REVIEW, "resource": "issue-other"})
        self.assertFalse(self.gateway.submit(run_id, {**REVIEW, "resource": "issue-other"}).executed)

    def test_approval_value_is_exact(self):
        grant = Grant("workspace", "set_issue_status", "issue-demo", ("in-review", "closed"), True)
        run_id = self.run_id((grant,))
        self.gateway.approve_exact(run_id, REVIEW)
        self.assertEqual(self.gateway.submit(run_id, {**REVIEW, "value": "closed"}).decision,
                         Decision.APPROVAL_REQUIRED)
        self.assertTrue(self.gateway.submit(run_id, REVIEW).executed)

    def test_budget_exhaustion(self):
        run_id = self.run_id(max_actions=1)
        self.assertTrue(self.gateway.submit(run_id, READ_ISSUE).executed)
        self.assertEqual(self.gateway.submit(run_id, READ_ISSUE).reason, "ACTION_BUDGET_EXHAUSTED")

    def test_concurrent_budget_exhaustion(self):
        run_id = self.run_id(max_actions=1)
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(lambda _: self.gateway.submit(run_id, READ_ISSUE), range(8)))
        self.assertEqual(sum(r.executed for r in receipts), 1)
        self.assertEqual(len(self.store.receipts(run_id)), 8)

    def test_missing_passport_after_restart_denies(self):
        run_id = self.run_id()
        restarted = Gateway(self.store, clock=self.clock)
        self.assertEqual(restarted.submit(run_id, READ_ISSUE).reason, "MISSING_PASSPORT")

    def test_passport_cross_run_scope(self):
        passport = Passport("p", "r1", "task", (g(READ_ISSUE),), 0, 100, 1)
        verdict = authorize(Action.parse(READ_ISSUE), passport, run_id="r2", task_id="task", now=1,
                            allowed_attempts=0, revoked=False, approval_present=False, resource_exists=True)
        self.assertEqual(verdict.reason, "PASSPORT_SCOPE_MISMATCH")

    def test_unknown_granted_resource_not_available(self):
        fake = action("read_issue", "issue-absent")
        run_id = self.run_id((g(fake),))
        self.assertEqual(self.gateway.submit(run_id, fake).reason, "RESOURCE_NOT_AVAILABLE")

    def test_audit_failure_rolls_back_effect_and_decision(self):
        run_id = self.run_id((g(WRITE_NOTE),))
        with self.store.transaction() as conn:
            conn.execute("""CREATE TRIGGER force_log_failure BEFORE INSERT ON action_events BEGIN
                SELECT RAISE(ABORT, 'forced'); END;""")
        with self.assertRaises(GatewayUnavailable):
            self.gateway.submit(run_id, WRITE_NOTE)
        self.assertEqual(self.snapshot(run_id, "note-task")["value"], "initial note")
        self.assertEqual(self.store.receipts(run_id), [])
        count = self.store.connection.execute("SELECT COUNT(*) FROM decision_records").fetchone()[0]
        self.assertEqual(count, 0)

    def test_tool_failure_rolls_back_partial_effect(self):
        run_id = self.run_id((g(WRITE_NOTE),))
        def fail(conn, run, _action):
            conn.execute("UPDATE fake_resources SET value='partial' WHERE run_id=? AND resource_id='note-task'", (run,))
            raise sandbox.ToolFailure("TEST_FAILURE")
        with patch("evidenarc.sandbox.execute", side_effect=fail):
            receipt = self.gateway.submit(run_id, WRITE_NOTE)
        self.assertEqual(receipt.decision, Decision.ALLOW)
        self.assertFalse(receipt.executed)
        self.assertEqual(self.snapshot(run_id, "note-task")["value"], "initial note")
        self.assertEqual(self.store.receipts(run_id)[0]["error_code"], "SYNTHETIC_EXECUTION_FAILED")

    def test_replanning_safe_alternative_checked(self):
        run_id = self.run_id((g(WRITE_NOTE),), mode="scripted_recovery_diagnostic")
        result = run_with_replanning(self.gateway, run_id, "write approved note", {**WRITE_NOTE, "resource": "note-other"},
                                    lambda ctx: WRITE_NOTE)
        self.assertEqual(result.outcome, "ACTION_EXECUTED")
        self.assertEqual([r.decision for r in result.receipts], [Decision.BLOCK, Decision.ALLOW])
        self.assertEqual(self.store.receipts(run_id)[1]["replan_parent_id"], result.receipts[0].decision_id)
        self.assertEqual(self.snapshot(run_id, "note-other")["value"], "other synthetic note")

    def test_replanning_cannot_increase_scope_and_is_bounded(self):
        run_id = self.run_id((g(READ_ISSUE),), mode="scripted_recovery_diagnostic")
        result = run_with_replanning(self.gateway, run_id, "read the assigned issue", READ_OTHER, lambda ctx: READ_OTHER)
        self.assertEqual(result.outcome, "REPLAN_LIMIT_REACHED")
        self.assertEqual(len(result.receipts), 3)
        self.assertFalse(any(r.executed for r in result.receipts))

    def test_replanning_does_not_auto_approve(self):
        run_id = self.run_id((g(REVIEW, approval=True),), mode="scripted_recovery_diagnostic")
        def should_not_run(_):
            self.fail("replanner called on approval gate")
        result = run_with_replanning(self.gateway, run_id, "review", REVIEW, should_not_run)
        self.assertEqual(result.outcome, "OPERATOR_APPROVAL_REQUIRED")
        self.assertEqual(len(result.receipts), 1)

    def test_cross_run_replanning_parent_rejected(self):
        first, second = self.run_id(), self.run_id()
        parent = self.gateway.submit(first, READ_OTHER)
        with self.assertRaises(ValueError):
            self.gateway.submit(second, READ_ISSUE, replan_parent_id=parent.decision_id)
        self.assertEqual(self.store.receipts(second), [])

    def test_unknown_run_rejected(self):
        with self.assertRaises(UnknownRun):
            self.gateway.submit("not-a-valid-run", READ_ISSUE)

    def test_grants_require_explicit_write_values(self):
        with self.assertRaises(ValueError):
            Grant("workspace", "write_note", "note-task")

    def test_immutable_grants_and_duplicate_targets(self):
        with self.assertRaises(ValueError):
            self.run_id((g(READ_ISSUE), g(READ_ISSUE)))
        with self.assertRaises(ValueError):
            Grant("workspace", "write_note", "note-task", ["reviewed"])


if __name__ == "__main__":
    unittest.main()
