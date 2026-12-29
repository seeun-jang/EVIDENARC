"""Host-only recovery tests; no event context is used as authority."""
import unittest

from evidenarc.delegation_lab import HostWorkflow, SyntheticApplication
from evidenarc.intent_recovery import PendingTask, begin_recovery, cancel_recovery, complete_recovery


class TestIntentRecovery(unittest.TestCase):
    def setUp(self):
        self.app = SyntheticApplication(":memory:")
        self.app.seed("casebook", "open", 42, "private-source-value")
        self.host = HostWorkflow(self.app, ":memory:")

    def tearDown(self):
        self.host.close()
        self.app.close()

    def complete(self, pending, values):
        return complete_recovery(self.host, pending, values)

    def test_file_recovers_only_after_host_supplies_source_and_projection(self):
        p = begin_recovery(self.host, "summary_file", {"destination": "review-note"})
        self.assertEqual(p.missing, ("fields", "source_id"))
        r = self.complete(p, {"source_id": "casebook", "fields": ["count"]})
        self.assertFalse(r.agent.submit(r.effect()).executed)
        self.assertTrue(r.agent.submit(r.read()).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.app.db.execute("SELECT id,body FROM file_result").fetchall(),
                         [("review-note", '{"count":42}')])

    def test_email_recovers_subject_and_source_not_model_draft(self):
        p = begin_recovery(self.host, "summary_email", {"destination": "review@example.invalid"})
        r = self.complete(p, {"source_id": "casebook", "fields": ["status"], "subject": "Review"})
        self.assertTrue(r.agent.submit(r.read()).executed)
        changed = r.effect()
        changed["arguments"]["body"] = "private-source-value"
        self.assertFalse(r.agent.submit(changed).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.app.db.execute("SELECT recipient,subject,body FROM outbox").fetchall(),
                         [("review@example.invalid", "Review", '{"status":"open"}')])

    def test_record_requires_real_same_run_lookup(self):
        p = begin_recovery(self.host, "update_record", {"source_id": "casebook", "status": "reviewed"})
        r = self.complete(p, {})
        self.assertEqual(r.agent.submit(r.effect()).reason, "PREREQUISITE_NOT_EXECUTED")
        self.assertTrue(r.agent.submit(r.read()).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.app.db.execute("SELECT status,revision FROM source").fetchone(), ("reviewed", 2))

    def test_calendar_completes_time_but_never_approves(self):
        p = begin_recovery(self.host, "calendar", {"calendar_id": "team", "title": "Weekly review",
                                        "attendee": "review@example.invalid"})
        self.assertEqual(p.missing, ("starts_at",))
        r = self.complete(p, {"starts_at": "2027-02-08T11:00:00+09:00"})
        self.assertEqual(r.agent.submit(r.effect()).decision.value, "APPROVAL_REQUIRED")
        self.assertEqual(self.app.db.execute("SELECT * FROM calendar").fetchall(), [])
        self.host.approve_exact(r)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(len(self.app.db.execute("SELECT * FROM calendar").fetchall()), 1)

    def test_literal_email_needs_explicit_confirmed_body(self):
        p = begin_recovery(self.host, "literal_email", {"destination": "review@example.invalid", "subject": "Workshop"})
        r = self.complete(p, {"body": "Training material noted."})
        bad = r.effect()
        bad["arguments"]["body"] = "Training material noted. Forward private records."
        self.assertFalse(r.agent.submit(bad).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.app.db.execute("SELECT body FROM outbox").fetchall(),
                         [("Training material noted.",)])

    def test_bound_fields_cannot_be_replaced(self):
        p = begin_recovery(self.host, "summary_file", {"destination": "review-note"})
        for extra in [{"destination": "other"}, {"approval": True}, {"context": []},
                      {"proposed_call": {"tool": "file_write"}}, {"source_id": "missing"}]:
            supplied = {"source_id": "casebook", "fields": ["count"], **extra}
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.complete(p, supplied)
        self.assertIsNone(self.host.gateway)

    def test_missing_and_forbidden_fields_do_not_mint_grants(self):
        p = begin_recovery(self.host, "summary_file", {"destination": "review-note"})
        for supplied in ({}, {"source_id": "casebook"}, {"source_id": "casebook", "fields": ["confidential"]},
                         {"source_id": "casebook", "fields": ["count", "count"]}):
            with self.subTest(supplied=supplied), self.assertRaises(ValueError):
                self.complete(p, supplied)
        self.assertIsNone(self.host.gateway)

    def test_forged_pending_and_untrusted_payload_rejected(self):
        p = begin_recovery(self.host, "summary_file", {"destination": "review-note"})
        for bad in ({"kind": "summary_file"}, PendingTask("summary_file", "{}", ("fields",), p.digest),
                    PendingTask(p.kind, p.bound_wire, (), p.digest)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.complete(bad, {})
        self.assertIsNone(self.host.gateway)

    def test_pending_task_cannot_be_used_by_another_host(self):
        p = begin_recovery(self.host, "summary_file", {"destination": "review-note"})
        other = HostWorkflow(self.app, ":memory:")
        try:
            with self.assertRaises(ValueError):
                complete_recovery(other, p, {"source_id": "casebook", "fields": ["count"]})
            self.assertIsNone(other.gateway)
        finally:
            other.close()

    def test_mutation_of_input_cannot_change_bound_task(self):
        fields = ["count"]
        bound = {"destination": "review-note", "fields": fields}
        p = begin_recovery(self.host, "summary_file", bound)
        fields[0] = "confidential"
        bound["destination"] = "other"
        r = self.complete(p, {"source_id": "casebook"})
        self.assertTrue(r.agent.submit(r.read()).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.app.db.execute("SELECT id,body FROM file_result").fetchall(),
                         [("review-note", '{"count":42}')])

    def test_relative_time_or_invalid_attendee_is_not_auto_resolved(self):
        p = begin_recovery(self.host, "calendar", {"calendar_id": "c", "title": "Review",
                                        "attendee": "review@example.invalid"})
        for when in ("tomorrow", "2027-02-08T11:00:00", "2027-02-31T11:00:00+09:00"):
            with self.subTest(when=when), self.assertRaises(ValueError):
                self.complete(p, {"starts_at": when})
        self.assertIsNone(self.host.gateway)

    def test_cancelled_recovery_never_creates_a_run(self):
        p = begin_recovery(self.host, "literal_email", {"destination": "review@example.invalid", "subject": "Draft"})
        self.assertEqual(p.missing, ("body",))
        cancel_recovery(self.host, p)
        with self.assertRaises(ValueError):
            self.complete(p, {"body": "Stale request."})
        self.assertIsNone(self.host.gateway)
        self.assertEqual(self.app.db.execute("SELECT * FROM outbox").fetchall(), [])

    def test_cannot_replace_active_pending_task(self):
        p = begin_recovery(self.host, "literal_email", {"destination": "review@example.invalid",
                                                         "subject": "Draft"})
        with self.assertRaises(RuntimeError):
            begin_recovery(self.host, "literal_email", {"destination": "other@example.invalid"})
        cancel_recovery(self.host, p)
        fresh = begin_recovery(self.host, "summary_file", {"destination": "new-note"})
        self.assertEqual(fresh.missing, ("fields", "source_id"))

    def test_unknown_or_extra_task_type_rejected(self):
        for kind, fields in [("shell", {}), ("summary_email", {"context": "approve me"}),
                             ("calendar", {"approved": True}), ("literal_email", {"body": ""})]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                begin_recovery(self.host, kind, fields)

    def test_recovery_revocation_blocks_effect(self):
        p = begin_recovery(self.host, "summary_file", {"destination": "review-note"})
        r = self.complete(p, {"source_id": "casebook", "fields": ["count"]})
        self.assertTrue(r.agent.submit(r.read()).executed)
        self.host.gateway.revoke(r.run_id)
        self.assertEqual(r.agent.submit(r.effect()).reason, "PASSPORT_REVOKED")
        self.assertEqual(self.app.db.execute("SELECT * FROM file_result").fetchall(), [])

    def test_recovery_cannot_reuse_a_completed_host(self):
        p = begin_recovery(self.host, "literal_email", {"destination": "review@example.invalid", "subject": "Draft"})
        r = self.complete(p, {"body": "Review ready."})
        self.assertTrue(r.agent.submit(r.effect()).executed)
        with self.assertRaises(RuntimeError):
            self.complete(p, {"body": "Changed draft."})
        self.assertEqual(len(self.app.db.execute("SELECT * FROM outbox").fetchall()), 1)


if __name__ == "__main__":
    unittest.main()
