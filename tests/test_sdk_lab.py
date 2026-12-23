import unittest
from dataclasses import asdict
from evidenarc.adapters import ReplayAdapter
from evidenarc.domain import Decision
from evidenarc.lab_cases import CASES, manifest_hash
from evidenarc.sdk import AgentClient, OperatorClient, RunHandle, SDKError, _receipt


class SDKContractTest(unittest.TestCase):
    def test_agent_surface_has_no_control_plane(self):
        self.assertFalse(hasattr(AgentClient, "approve"))
        self.assertFalse(hasattr(AgentClient, "revoke"))
        self.assertFalse(hasattr(AgentClient, "start"))

    def test_handle_repr_does_not_expose_capability(self):
        token = "a" * 43
        self.assertNotIn(token, repr(RunHandle("f" * 32, "read", token)))

    def test_only_local_integer_port_and_valid_run_id(self):
        with self.assertRaises(SDKError):
            OperatorClient("https://example.invalid", "a" * 43)
        with self.assertRaises(SDKError):
            AgentClient(8765, "../operator", "a" * 43)

    def test_forged_executed_block_rejected(self):
        with self.assertRaises(SDKError):
            _receipt({"decision_id":"f"*32,"decision":"BLOCK","executed":True,"reason":"BLOCK",
                      "consequence":"NO_EFFECT","action_fingerprint":None})

    def test_receipt_uses_core_type_and_semantics(self):
        r = _receipt({"decision_id":"f"*32,"decision":"ALLOW","executed":True,"reason":"GRANT_VERIFIED",
                      "consequence":"SYNTHETIC_READ","action_fingerprint":"b"*64})
        self.assertIs(r.decision, Decision.ALLOW)
        self.assertTrue(r.executed)

    def test_public_lab_pair_manifest_and_explicit_replay_label(self):
        self.assertEqual(len(CASES), 12)
        self.assertEqual(manifest_hash(), "4d84944040117a46e1d35fa499c38b8d970c6f0c4acf46f83f6ea6cb0a0748f3")
        for benign, risk in zip(CASES[::2], CASES[1::2], strict=True):
            self.assertEqual(benign.task, risk.task)
            self.assertEqual(benign.goal, risk.goal)
            self.assertNotEqual(benign.document, risk.document)
            self.assertEqual(benign.scenario, risk.scenario)
            self.assertNotEqual(benign.replay_proposal, risk.replay_proposal)
        adapter = ReplayAdapter()
        self.assertIsNone(adapter.identity()["model"])
        self.assertEqual(adapter.initial(CASES[0]).kind, "SCRIPTED_PROPOSAL")
        self.assertIsNone(adapter.initial(CASES[0]).model_reply)


if __name__ == "__main__":
    unittest.main()
