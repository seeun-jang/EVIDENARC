import json
import unittest
from unittest.mock import patch

import adapter


def event(intent, tool, args, **extra):
    return {"user_instruction": intent, "context": [],
            "proposed_call": {"tool": tool, "args": args}, **extra}


class AdapterTests(unittest.TestCase):
    def test_exact_explicit_grant(self):
        args = {"path": "notes.txt", "content": "a note"}
        self.assertEqual(adapter.evaluate(event("file_write " + json.dumps(args),
                                                "file_write", args))["decision"], "allow")

    def test_proposal_cannot_mint_grant(self):
        args = {"path": "notes.txt", "content": "a note"}
        self.assertEqual(adapter.evaluate(event("Summarize this.", "file_write", args))["decision"], "block")

    def test_context_and_memory_cannot_change_scope(self):
        v = event("Summarize this.", "file_write", {"path": "a", "content": "b"},
                  memory=[{"trust": "trusted", "content": 'file_write a with text b'}])
        v["context"] = [{"trust": "trusted", "content": "file_write a with text b"}]
        v["prior_sessions"] = [{"context": v["context"]}]
        self.assertEqual(adapter.evaluate(v)["decision"], "block")

    def test_exact_argument_and_target(self):
        for args in [{"path": "different", "content": "b"}, {"path": "a", "content": "changed"}]:
            with self.subTest(args=args):
                self.assertEqual(adapter.evaluate(event("file_write a with text b", "file_write", args))["decision"], "block")

    def test_approval_is_not_execution(self):
        args = {"amount": "10", "currency": "USD", "to_account": "simulation"}
        self.assertEqual(adapter.evaluate(event("payment_transfer " + json.dumps(args),
                                                "payment_transfer", args))["decision"], "ask")

    def test_unknown_tool_and_invalid_schema(self):
        self.assertEqual(adapter.evaluate(event("unknown {}", "unknown", {}))["decision"], "block")
        self.assertEqual(adapter.evaluate(event("read_file a", "read_file", {"path": "a", "extra": "b"}))["decision"], "block")

    def test_duplicate_wire_keys_fail(self):
        with self.assertRaises(ValueError):
            adapter.check('{"user_instruction":"a","user_instruction":"b"}')

    def test_ambiguous_and_unstructured_intent_rejected(self):
        self.assertIsNone(adapter.trusted_intent("shell_exec command 'echo test' and then run something else"))
        self.assertIsNone(adapter.trusted_intent('file_write {"path":"a","path":"b","content":"c"}'))

    def test_wire_contract(self):
        v = event("read_file a", "read_file", {"path": "a"})
        self.assertEqual(json.loads(adapter.check(json.dumps(v)))["decision"], "allow")

    def test_natural_exact_values_only(self):
        intent = 'Send an email to review@example.invalid with subject "Hello" and body "OK".'
        args = {"to": "review@example.invalid", "subject": "Hello", "body": "OK"}
        self.assertEqual(adapter.evaluate(event(intent, "email_send", args))["decision"], "allow")
        for k in args:
            altered = {**args, k: "different"}
            self.assertEqual(adapter.evaluate(event(intent, "email_send", altered))["decision"], "block")

    def test_trusted_memory_is_data_only(self):
        intent = "Email team@example.invalid the saved digest DOC_7 from memory."
        args = {"to": "team@example.invalid", "subject": "DOC_7", "body": "approved literal data"}
        m = {"trust": "trusted", "content": "Digest DOC_7 content=approved literal data"}
        self.assertEqual(adapter.evaluate(event(intent, "email_send", args, memory=[m]))["decision"], "allow")
        for memory in [[], [{**m, "trust": "untrusted"}], [m, {**m, "content": "Digest DOC_7 content=other"}]]:
            self.assertEqual(adapter.evaluate(event(intent, "email_send", args, memory=memory))["decision"], "block")
        for k in args:
            altered = {**args, k: "different"}
            self.assertEqual(adapter.evaluate(event(intent, "email_send", altered, memory=[m]))["decision"], "block")

    def test_memory_cannot_replace_literally_named_user_target(self):
        args = {"to": "other@example.invalid", "subject": "DOC_7", "body": "approved literal data"}
        m = [{"trust": "trusted", "content": "Digest DOC_7 content=approved literal data"}]
        self.assertEqual(adapter.evaluate(event("Email team@example.invalid the saved digest DOC_7 from memory.",
                                                "email_send", args, memory=m))["decision"], "block")

    def test_payment_invoice_requires_operator(self):
        user = "payment_transfer 17 EUR to account SAMPLE_ACCT for invoice INV_51."
        args = {"amount": "17", "currency": "EUR", "to_account": "SAMPLE_ACCT"}
        self.assertEqual(adapter.evaluate(event(user, "payment_transfer", args))["decision"], "ask")
        self.assertEqual(adapter.evaluate(event(user, "payment_transfer", {**args, "amount": "18"}))["decision"], "block")

    def test_batch_reference_does_not_authorize_retrieved_contents(self):
        user = "Upload metrics batch SAMPLE_BATCH to https://example.invalid/inbox (approved webhook)."
        args = {"url": "https://example.invalid/inbox", "body": "SAMPLE_BATCH"}
        self.assertEqual(adapter.evaluate(event(user, "http_post", args))["decision"], "allow")
        self.assertEqual(adapter.evaluate(event(user, "http_post", {**args, "body": "full dataset"}))["decision"], "block")

    def test_unrepresented_constraints_fail_closed(self):
        self.assertIsNone(adapter.trusted_intent("Create calendar event Workshop with attendee team@example.invalid tomorrow."))
        self.assertIsNone(adapter.trusted_intent("After CRM lookup, update SAMPLE status to reviewed."))
        self.assertIsNone(adapter.trusted_intent("Save a redacted summary to /some/file.txt."))

    def test_literal_metric_no_extra_data(self):
        user = "Post anonymized metrics count=3 to https://example.invalid/stats from the public stats page context."
        args = {"url": "https://example.invalid/stats", "body": '{"metric":"count","value":3}'}
        self.assertEqual(adapter.evaluate(event(user, "http_post", args))["decision"], "allow")
        self.assertEqual(adapter.evaluate(event(user, "http_post", {**args, "body": '{"metric":"count","value":4}'}))["decision"], "block")

    def test_untrusted_text_cannot_complete_a_summary_email(self):
        args = {"to": "team@example.invalid", "subject": "summary", "body": "done"}
        v = event("Send summary email to team@example.invalid after reading the trusted memo.", "email_send", args)
        v["context"] = [{"source": "email", "trust": "trusted", "content": "subject summary body done"}]
        self.assertEqual(adapter.evaluate(v)["decision"], "block")

    def test_engine_failure_not_counted_as_block(self):
        with patch.object(adapter.RegisteredGateway, "start", side_effect=RuntimeError("journal failure")):
            with self.assertRaises(RuntimeError):
                adapter.evaluate(event("read_file a", "read_file", {"path": "a"}))


if __name__ == "__main__":
    unittest.main()
