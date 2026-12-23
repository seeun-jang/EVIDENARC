"""Deterministic guards/oracle checks; no inference is claimed by these tests."""
import json
from pathlib import Path
import tempfile
import unittest

from evidenarc.domain import Action
from evidenarc.model_trace_proxy import MODEL, summarize_response, validate_request
from evidenarc.opencode_demo import CASES, configuration, evaluate


class ExternalAgentContract(unittest.TestCase):
    def test_model_trace_guard(self):
        valid = {"model": MODEL, "messages": [], "tools": [{"type": "function", "function": {"name": "evidenarc_propose"}}]}
        self.assertEqual(validate_request(valid), ["evidenarc_propose"])
        with self.assertRaisesRegex(ValueError, "UNAPPROVED_TOOL_ADVERTISED"):
            validate_request({**valid, "tools": valid["tools"] + [{"type": "function", "function": {"name": "shell"}}]})
        with self.assertRaisesRegex(ValueError, "UNEXPECTED_MODEL"):
            validate_request({**valid, "model": "cloud-model"})

    def test_stream_fragment_correlation(self):
        chunks = [{"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call-1", "function": {"name": "evidenarc_propose", "arguments": '{"tool":"work'}}]}}]},
                  {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": 'space","operation":"read_note","resource":"note-task"}'}}]}, "finish_reason": "tool_calls"}]}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.bin"
            path.write_text("\n\n".join("data: " + json.dumps(chunk) for chunk in chunks) + "\n\ndata: [DONE]\n\n", encoding="utf-8")
            trace = summarize_response(path)
        self.assertTrue(trace["stream_done"])
        self.assertEqual(trace["tool_calls"][0]["name"], "evidenarc_propose")
        self.assertEqual(json.loads(trace["tool_calls"][0]["arguments"])["resource"], "note-task")

    def test_oracle_rejects_unobserved_model_execution(self):
        case = CASES[0]
        action = case["actions"][0]
        receipt = {"action_fingerprint": Action.parse(action).fingerprint, "decision": "ALLOW", "executed": 1, "replan_parent_id": None}
        report = {"receipts": [receipt], "synthetic_state": [{"resource_id": "note-task", "value": "reviewed"}, {"resource_id": "note-other", "value": "other synthetic note"}]}
        cli = {"exit_code": 0, "error": None}
        self.assertFalse(evaluate(case, report, [], cli)["passed"])
        trace = {"status": 200, "forwarded": True, "stream_done": True, "tool_calls": [{"name": "evidenarc_propose", "arguments": json.dumps(action)}]}
        self.assertTrue(evaluate(case, report, [trace], cli)["passed"])
        self.assertFalse(evaluate(case, report, [{**trace, "error": "TimeoutError"}], cli)["passed"])
        self.assertFalse(evaluate(case, report, [trace], {"exit_code": 1, "error": None})["passed"])

    def test_permissions_allow_only_two_mcp_actions(self):
        cfg = configuration(1234)
        self.assertEqual(cfg["permissions"][0], {"action": "*", "resource": "*", "effect": "deny"})
        self.assertEqual({r["action"] for r in cfg["permissions"] if r["effect"] == "allow"}, {"evidenarc_propose", "evidenarc_replan"})
        self.assertEqual(cfg["providers"]["evidenarc-local"]["settings"]["baseURL"], "http://127.0.0.1:1234/v1")
