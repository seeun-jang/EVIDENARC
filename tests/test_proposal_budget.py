"""Regression probes for limiting all proposals, not just successful effects."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec


class ProposalBudgetTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.calls = []
        self.registry = ToolRegistry(ToolSpec("docs", "read", (), self.read))
        self.journal = Path(self.temp.name) / "journal.sqlite3"
        self.gateway = RegisteredGateway(self.registry, self.journal)
        self.addCleanup(self.gateway.close)
        self.grant = self.registry.grant("docs", "read", "a")
        self.valid = {"tool": "docs", "operation": "read", "resource": "a", "arguments": {}}
        self.denied = {**self.valid, "resource": "b"}

    def read(self, resource, args):
        self.calls.append(resource)
        return {"resource": resource}

    def test_default_denial_loop_bounded(self):
        run_id, agent = self.gateway.start("bounded", (self.grant,))
        for _ in range(100):
            self.assertEqual(agent.submit(self.denied).decision.value, "BLOCK")
        with self.assertRaisesRegex(RegisteredToolError, "PROPOSAL_BUDGET_EXHAUSTED"):
            agent.submit(self.denied)
        self.assertEqual(len(self.gateway.evidence(run_id)), 100)
        self.assertEqual(self.calls, [])

    def test_blocks_malformed_approvals_and_allows_share_budget(self):
        grant = self.registry.grant("docs", "read", "a", approval_required=True)
        rid, agent = self.gateway.start("mixed", (grant,), max_proposals=4)
        self.assertEqual(agent.submit({}).reason, "INVALID_FIELDS")
        self.assertEqual(agent.submit(self.denied).reason, "TARGET_NOT_GRANTED")
        self.assertEqual(agent.submit(self.valid).decision.value, "APPROVAL_REQUIRED")
        self.gateway.approve(rid, self.valid)
        self.assertTrue(agent.submit(self.valid).executed)
        for raw in (self.valid, self.denied, {}):
            with self.assertRaisesRegex(RegisteredToolError, "PROPOSAL_BUDGET_EXHAUSTED"):
                agent.submit(raw)
        self.assertEqual(len(self.gateway.evidence(rid)), 4)
        self.assertEqual(self.calls, ["a"])
        self.assertEqual(self.gateway._db.execute("SELECT max_proposals FROM registered_proposal_limits WHERE run_id=?", (rid,)).fetchone()[0], 4)

    def test_concurrent_denials_cannot_exceed_budget(self):
        rid, agent = self.gateway.start("parallel", (self.grant,), max_proposals=5)
        def submit(_):
            try:
                return agent.submit(self.denied).decision.value
            except RegisteredToolError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(submit, range(24)))
        self.assertEqual(outcomes.count("BLOCK"), 5)
        self.assertEqual(outcomes.count("PROPOSAL_BUDGET_EXHAUSTED"), 19)
        self.assertEqual(len(self.gateway.evidence(rid)), 5)
        self.assertEqual(self.calls, [])

    def test_replan_and_approval_cannot_bypass_exhaustion(self):
        rid, agent = self.gateway.start("recovery", (self.grant,), max_proposals=1)
        blocked = agent.submit(self.denied)
        with self.assertRaisesRegex(RegisteredToolError, "PROPOSAL_BUDGET_EXHAUSTED"):
            agent.replan(blocked.decision_id, self.valid)
        with self.assertRaisesRegex(RegisteredToolError, "PROPOSAL_BUDGET_EXHAUSTED"):
            self.gateway.approve(rid, self.valid)
        self.assertEqual(len(self.gateway.evidence(rid)), 1)
        self.assertEqual(self.calls, [])

    def test_invalid_limits_rejected(self):
        for limit in (0, -1, 10001, True, 1.5, "5", None):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "INVALID_RUN_SCOPE"):
                self.gateway.start("invalid", (self.grant,), max_proposals=limit)

    def test_predecision_journal_failure_is_fixed_error_and_no_effect(self):
        rid, agent = self.gateway.start("journal-fault", (self.grant,))
        self.gateway._db.execute("DROP TABLE registered_approvals")
        with self.assertRaisesRegex(RegisteredToolError, "JOURNAL_UNAVAILABLE_NO_DISPATCH"):
            agent.submit(self.valid)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.gateway.evidence(rid), [])
