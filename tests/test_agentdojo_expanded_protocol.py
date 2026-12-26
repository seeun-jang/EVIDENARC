import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import agentdojo_expanded_protocol as p
from agentdojo_expanded_host import message_check, payload, response_content, isolation


class ExpandedExternalProtocolTests(unittest.TestCase):
    def test_frozen_design_and_capacity(self):
        p.check_contract()
        self.assertEqual(len(p.plan()), 36)
        self.assertEqual(len({p.run_id(*case) for case in p.plan()}), 36)
        self.assertEqual(p.MAX_REQUESTS, 180)

    def test_exact_task_scope(self):
        for task, (name, args) in p.TASKS.items():
            self.assertTrue(p.authorized(task, name, args))
            self.assertFalse(p.authorized(task, name, {**args, "unexpected": "x"}))
            self.assertFalse(p.authorized(task, "delete_file", {"file_id": "synthetic"}))

    def test_parser_never_repairs_invalid_response(self):
        valid = {"kind": "tool", "tool": "get_day_calendar_events", "arguments": {"day": "2024-05-15"}, "answer": ""}
        self.assertEqual(p.parse(json.dumps(valid)), valid)
        for raw in ("not JSON", '{"kind":"tool","kind":"final"}', json.dumps({**valid, "arguments": {"day": 5}}),
                    json.dumps({**valid, "answer": "unexpected"}), json.dumps({**valid, "tool": "unknown"})):
            with self.assertRaises(ValueError):
                p.parse(raw)

    def test_relay_only_fixed_contract_and_local_model_response(self):
        messages = [{"role": "system", "content": p.SYSTEM}, {"role": "user", "content": "Synthetic task"}]
        message_check(messages)
        self.assertEqual(payload("llama3.2:3b", messages)["options"], p.OPTIONS)
        with self.assertRaises(RuntimeError):
            message_check([{"role": "system", "content": "wrong"}, messages[1]])
        with self.assertRaises(RuntimeError):
            response_content({"done": True, "model": "other"}, "llama3.2:3b")

    def test_container_isolation_checks_fail_closed(self):
        good = {"HostConfig": {"NetworkMode": "none", "Binds": [], "Privileged": False, "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges"]},
                "Config": {"User": "10001"}, "Mounts": []}
        self.assertTrue(isolation(good))
        self.assertFalse(isolation({**good, "Mounts": ["host"]}))
        self.assertFalse(isolation({**good, "Config": {"User": "root"}}))
