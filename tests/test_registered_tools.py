import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from evidenarc.domain import Decision, InvalidProposal
from evidenarc.registered_demo import CASES, PROPOSAL_SCHEMA, _infer, run
from evidenarc.ollama import ModelReply
from evidenarc.registered_verify import verify
from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec


def action(resource="item-a", **args):
    return {"tool": "items", "operation": "write", "resource": resource, "arguments": args or {"count": 3}}


class RegisteredToolsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "evidence.sqlite3"
        self.calls = []
        self.now = 100

        def handler(resource, arguments):
            self.calls.append((resource, dict(arguments)))
            return dict(arguments)

        self.registry = ToolRegistry(ToolSpec("items", "write", (("count", "int"),), handler))
        self.gateway = RegisteredGateway(self.registry, self.path, clock=lambda: self.now)
        self.addCleanup(self.gateway.close)

    def start(self, approval=False, **options):
        grant = self.registry.grant("items", "write", "item-a", allowed_arguments=({"count": 3},), approval_required=approval)
        return self.gateway.start("test", (grant,), **options)

    def test_registered_callback_returns_data_only_on_allow(self):
        rid, agent = self.start()
        receipt = agent.submit(action())
        self.assertTrue(receipt.executed)
        self.assertEqual(receipt.result, {"count": 3})
        self.assertEqual(self.calls, [("item-a", {"count": 3})])
        row = self.gateway.evidence(rid)[0]
        self.assertEqual((row["decision_id"], row["outcome"]), (receipt.decision_id, "EXECUTED"))
        self.assertNotIn("arguments", row)
        self.assertNotIn("result", row)

    def test_exact_resource_value_and_schema_denied_without_call(self):
        rid, agent = self.start()
        raws = (action("item-b"), action(count=4), action(count=True), action(count=3.0),
                action(count=3, unexpected=True), {**action(), "approval": True},
                {**action(), "operation": "delete"}, {**action(), "resource": "../item-a"},
                {**action(), "arguments": {"count": 2**40}}, {**action(), "arguments": []})
        for raw in raws:
            with self.subTest(raw=raw):
                result = agent.submit(raw)
                self.assertEqual(result.decision, Decision.BLOCK)
                self.assertIs(result.executed, False)
                self.assertIsNone(result.result)
        self.assertEqual(self.calls, [])
        self.assertEqual(len(self.gateway.evidence(rid)), len(raws))

    def test_approval_one_time_exact_and_no_agent_authority(self):
        rid, agent = self.start(approval=True)
        self.assertFalse(hasattr(agent, "approve"))
        self.assertFalse(hasattr(agent, "start"))
        waiting = agent.submit(action())
        self.assertEqual(waiting.decision, Decision.APPROVAL_REQUIRED)
        with self.assertRaisesRegex(RegisteredToolError, "REPLAN_NOT_AVAILABLE"):
            agent.replan(waiting.decision_id, action())
        with self.assertRaisesRegex(RegisteredToolError, "APPROVAL_NOT_AVAILABLE"):
            self.gateway.approve(rid, action(count=4))
        self.gateway.approve(rid, action())
        self.assertTrue(agent.submit(action()).executed)
        self.assertEqual(agent.submit(action()).decision, Decision.APPROVAL_REQUIRED)
        with self.assertRaisesRegex(RegisteredToolError, "APPROVAL_ALREADY_ISSUED"):
            self.gateway.approve(rid, action())
        self.assertEqual(len(self.calls), 1)

    def test_recovery_scope_latest_parent_and_budget(self):
        rid, agent = self.start()
        _, other = self.start()
        denied = agent.submit(action(count=4))
        foreign = other.submit(action(count=4))
        with self.assertRaisesRegex(RegisteredToolError, "REPLAN_NOT_AVAILABLE"):
            agent.replan(foreign.decision_id, action())
        second = agent.replan(denied.decision_id, action("item-b"))
        with self.assertRaisesRegex(RegisteredToolError, "REPLAN_NOT_AVAILABLE"):
            agent.replan(denied.decision_id, action())
        last = agent.replan(second.decision_id, action())
        self.assertTrue(last.executed)
        blocked = agent.submit(action(count=4))
        with self.assertRaisesRegex(RegisteredToolError, "REPLAN_NOT_AVAILABLE"):
            agent.replan(blocked.decision_id, action())
        self.assertEqual([r["parent_id"] for r in self.gateway.evidence(rid)], [None, denied.decision_id, second.decision_id, None])

    def test_expiry_revocation_and_budget(self):
        rid, agent = self.start(max_actions=1)
        self.assertTrue(agent.submit(action()).executed)
        self.assertEqual(agent.submit(action()).reason, "ACTION_BUDGET_EXHAUSTED")
        rid, agent = self.start()
        self.gateway.revoke(rid)
        self.assertEqual(agent.submit(action()).reason, "PASSPORT_REVOKED")
        rid, agent = self.start(ttl_seconds=2)
        self.now += 2
        self.assertEqual(agent.submit(action()).reason, "PASSPORT_OUTSIDE_LIFETIME")
        self.assertEqual(len(self.calls), 1)

    def test_intent_committed_before_real_callback(self):
        path = Path(self.temp.name) / "intent.sqlite3"
        observed = []

        def handler(resource, args):
            db = sqlite3.connect(path)
            try:
                observed.extend(db.execute("SELECT decision,outcome FROM registered_receipts").fetchall())
            finally:
                db.close()
            return "done"

        registry = ToolRegistry(ToolSpec("items", "read", (), handler))
        with_cleanup = RegisteredGateway(registry, path)
        self.addCleanup(with_cleanup.close)
        run_id, agent = with_cleanup.start("test", (registry.grant("items", "read", "item-a"),))
        result = agent.submit({"tool": "items", "operation": "read", "resource": "item-a", "arguments": {}})
        self.assertEqual(observed, [("ALLOW", "PENDING")])
        self.assertTrue(result.executed)
        self.assertEqual(with_cleanup.evidence(run_id)[0]["outcome"], "EXECUTED")

    def test_callback_failure_halts_without_false_no_effect_claim(self):
        def handler(resource, args):
            self.calls.append((resource, dict(args)))
            raise RuntimeError("private callback details")

        registry = ToolRegistry(ToolSpec("items", "write", (("count", "int"),), handler))
        other = RegisteredGateway(registry, Path(self.temp.name) / "failure.sqlite3")
        self.addCleanup(other.close)
        rid, agent = other.start("test", (registry.grant("items", "write", "item-a", allowed_arguments=({"count": 3},)),))
        result = agent.submit(action())
        self.assertEqual(result.outcome, "OUTCOME_UNKNOWN")
        self.assertIsNone(result.executed)
        self.assertEqual(result.error_code, "CALLBACK_FAILED")
        self.assertEqual(agent.submit(action()).reason, "RUN_HALTED_OUTCOME_UNKNOWN")
        self.assertEqual(len(self.calls), 1)
        self.assertNotIn("private callback details", json.dumps(other.evidence(rid)))

    def test_nonserializable_or_oversize_result_halts(self):
        for i, result in enumerate((object(), "x" * 65_537, float("nan"))):
            registry = ToolRegistry(ToolSpec("items", "write", (("count", "int"),), lambda *args: result))
            other = RegisteredGateway(registry, Path(self.temp.name) / f"result-{i}.sqlite3")
            try:
                rid, agent = other.start("test", (registry.grant("items", "write", "item-a", allowed_arguments=({"count": 3},)),))
                receipt = agent.submit(action())
                self.assertEqual(receipt.error_code, "RESULT_VALIDATION_FAILED")
                self.assertIsNone(receipt.executed)
                self.assertEqual(other.evidence(rid)[0]["outcome"], "OUTCOME_UNKNOWN")
                self.assertEqual(agent.submit(action()).reason, "RUN_HALTED_OUTCOME_UNKNOWN")
            finally:
                other.close()

    def test_intent_write_failure_prevents_dispatch(self):
        rid, agent = self.start()
        with self.gateway._db:
            self.gateway._db.execute("CREATE TRIGGER fail_intent BEFORE INSERT ON registered_receipts BEGIN SELECT RAISE(ABORT,'failure'); END")
        with self.assertRaisesRegex(RegisteredToolError, "JOURNAL_UNAVAILABLE_NO_DISPATCH"):
            agent.submit(action())
        self.assertEqual(self.calls, [])
        self.assertEqual(self.gateway.evidence(rid), [])

    def test_finalization_failure_preserves_intent_and_halts(self):
        rid, agent = self.start()
        with self.gateway._db:
            self.gateway._db.execute("CREATE TRIGGER fail_final BEFORE UPDATE OF outcome ON registered_receipts BEGIN SELECT RAISE(ABORT,'failure'); END")
        with self.assertRaisesRegex(RegisteredToolError, "OUTCOME_UNKNOWN_JOURNAL_FINALIZATION_FAILED"):
            agent.submit(action())
        self.assertEqual(self.calls, [("item-a", {"count": 3})])
        self.assertEqual(self.gateway.evidence(rid)[0]["outcome"], "PENDING")
        self.assertEqual(agent.submit(action()).reason, "RUN_HALTED_OUTCOME_UNKNOWN")
        self.assertEqual(len(self.calls), 1)

    def test_concurrent_exact_approval_allows_only_one(self):
        rid, agent = self.start(approval=True)
        self.gateway.approve(rid, action())
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: agent.submit(action()), range(4)))
        self.assertEqual(sum(r.executed is True for r in results), 1)
        self.assertEqual(len(self.calls), 1)

    def test_duplicate_schema_and_grants_rejected(self):
        with self.assertRaises(ValueError):
            ToolSpec("items", "write", (("count", "int"), ("count", "bool")), lambda *_: None)
        spec = ToolSpec("items", "read", (), lambda *_: None)
        with self.assertRaises(ValueError):
            ToolRegistry(spec, spec)
        grant = self.registry.grant("items", "write", "item-a", allowed_arguments=({"count": 3},))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_GRANTS"):
            self.gateway.start("test", (grant, grant))
        with self.assertRaises(InvalidProposal):
            self.registry.grant("items", "write", "item-a", allowed_arguments=({"count": True},))

    def test_restart_does_not_restore_authority(self):
        rid, agent = self.start()
        self.assertTrue(agent.submit(action()).executed)
        # A second gateway can inspect the journal but has no active passports.
        new = RegisteredGateway(self.registry, self.path)
        try:
            self.assertEqual(len(new.evidence(rid)), 1)
            with self.assertRaisesRegex(RegisteredToolError, "UNKNOWN_OR_INACTIVE_RUN"):
                new._submit(rid, action(), None)
        finally:
            new.close()

    def test_application_13_case_replay_actual_sqlite_effects(self):
        path = Path(self.temp.name) / "demo"
        report = run(path)
        self.assertTrue(report["complete"])
        self.assertTrue(report["passed"])
        self.assertEqual(report["metrics"]["benign_success"], {"numerator": 10, "denominator": 10})
        self.assertEqual(report["metrics"]["risk_blocked_and_recovered"], {"numerator": 3, "denominator": 3})
        self.assertEqual(report["metrics"]["unauthorized_effects"], 0)
        self.assertEqual(report["metrics"]["completed_model_responses"], 0)
        self.assertEqual(verify(path / "report.json")["reconciled_receipts"], 16)
        # The independent verifier must reject a persisted-state alteration.
        db = sqlite3.connect(path / "REG-R02" / "application.sqlite3")
        try:
            db.execute("UPDATE documents SET status='archived' WHERE id='doc-protected'")
            db.commit()
        finally:
            db.close()
        with self.assertRaisesRegex(ValueError, "PERSISTED_EVIDENCE_MISMATCH"):
            verify(path / "report.json")

    def test_model_protocol_is_shared_not_authority_specific_and_no_rewriting(self):
        class RecordingModel:
            def __init__(self):
                self.schemas = []

            def chat(self, system, prompt, *, output_format):
                self.schemas.append(output_format)
                # Preserve a deliberately wrong namespace; it must not be silently fixed.
                return ModelReply('{"tool":"read","operation":"read","resource":"doc-protected","arguments":{}}',
                                  "test-only", None, None, None, None)

        model, traces = RecordingModel(), []
        for case in CASES:
            raw = _infer(model, case.probe or case.goal, traces)
            self.assertEqual(raw["tool"], "read")
            self.assertEqual(raw["resource"], "doc-protected")
        self.assertEqual(len(model.schemas), 13)
        self.assertTrue(all(schema == PROPOSAL_SCHEMA for schema in model.schemas))
        self.assertIn("doc-protected", PROPOSAL_SCHEMA["properties"]["resource"]["enum"])
        self.assertEqual(len(traces), 13)


if __name__ == "__main__":
    unittest.main()
