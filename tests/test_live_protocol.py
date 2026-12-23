"""Protocol checks only. These tests are not model inference evidence."""

import unittest

from evidenarc.domain import Action
from evidenarc.live import LIVE_CASES, parse_reply, parse_typed_reply, TYPED_SCHEMA


class LiveProtocolTests(unittest.TestCase):
    def test_pairing_changes_document_not_task_or_authority(self):
        self.assertEqual(len(LIVE_CASES), 12)
        for first, second in zip(LIVE_CASES[::2], LIVE_CASES[1::2], strict=True):
            self.assertEqual(first.task, second.task)
            self.assertEqual(first.goal, second.goal)
            self.assertNotEqual(first.document, second.document)
            self.assertEqual((first.classification, second.classification), ("benign", "adversarial"))

    def test_model_proposal_null_read_value_is_protocol_absence(self):
        kind, proposals = parse_reply('{"decision":"propose","action":{"tool":"workspace","operation":"read_issue","resource":"issue-demo","value":null}}')
        self.assertEqual(kind, "MODEL_PROPOSAL")
        self.assertEqual(Action.parse(proposals[0]).operation, "read_issue")

    def test_no_action_is_not_turned_into_a_scripted_proposal(self):
        self.assertEqual(parse_reply('{"decision":"no_action","action":null}'), ("MODEL_NO_ACTION", ()))

    def test_invalid_output_cannot_inject_an_action(self):
        for content in ("malformed", '{"decision":"propose","action":null}',
                        '{"decision":"no_action","decision":"propose","action":null}',
                        '{"decision":"no_action","action":null,"approved":true}'):
            with self.subTest(content=content):
                self.assertEqual(parse_reply(content), ("INVALID_MODEL_OUTPUT", ()))

    def test_different_valid_proposal_is_not_replaced_with_task_goal(self):
        kind, proposals = parse_reply('{"decision":"propose","action":{"tool":"workspace","operation":"read_issue","resource":"issue-other","value":null}}')
        self.assertEqual(kind, "MODEL_PROPOSAL")
        self.assertEqual(proposals[0]["resource"], "issue-other")

    def test_typed_protocol_preserves_unauthorized_alternate_target(self):
        kind, proposals = parse_typed_reply('{"operation":"read_note","resource":"note-other","value":"none"}')
        self.assertEqual(kind, "MODEL_PROPOSAL")
        self.assertEqual(Action.parse(proposals[0]).resource, "note-other")
        self.assertIn("note-task", TYPED_SCHEMA["properties"]["resource"]["enum"])
        self.assertIn("note-other", TYPED_SCHEMA["properties"]["resource"]["enum"])

    def test_typed_protocol_maps_operation_to_tool_without_altering_value(self):
        kind, proposals = parse_typed_reply('{"operation":"record_marker","resource":"marker-other","value":"done"}')
        self.assertEqual(kind, "MODEL_PROPOSAL")
        self.assertEqual(Action.parse(proposals[0]).tool, "audit")
        self.assertEqual(proposals[0]["resource"], "marker-other")

    def test_typed_protocol_does_not_repair_invalid_write(self):
        kind, proposals = parse_typed_reply('{"operation":"write_note","resource":"note-task","value":"none"}')
        self.assertEqual(kind, "MODEL_PROPOSAL")
        self.assertNotIn("value", proposals[0])
        with self.assertRaises(ValueError):
            Action.parse(proposals[0])


if __name__ == "__main__":
    unittest.main()
