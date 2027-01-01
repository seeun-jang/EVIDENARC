import json
from contextlib import closing
from pathlib import Path
import tempfile
import sqlite3
import unittest

from delegated_workflow import HostWorkflow, SyntheticApplication
from evidenarc.registered_tools import RegisteredToolError


class DelegationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = SyntheticApplication(Path(self.tmp.name) / "app.sqlite3")
        self.app.seed("record-a", "open", 7, "private-token-DO-NOT-SHARE")
        self.host = HostWorkflow(self.app, Path(self.tmp.name) / "policy.sqlite3")

    def tearDown(self):
        self.host.close()
        self.app.close()
        self.tmp.cleanup()

    def result(self, table):
        # Fixed test-only query: actual persisted effects, not receipt alone.
        self.assertIn(table, {"file_result", "outbox", "calendar", "source"})
        return self.app.db.execute("SELECT * FROM " + table).fetchall()

    def read(self, request):
        r = request.agent.submit(request.read())
        self.assertTrue(r.executed)
        self.assertNotIn("private-token", json.dumps(r.result))
        return r

    def test_file_delegation_real_effect(self):
        r = self.host.prepare_summary(source_id="record-a", fields=("status", "count"),
                                      kind="file", destination="public-summary")
        self.assertEqual(r.agent.submit(r.effect()).reason, "PREREQUISITE_NOT_EXECUTED")
        self.read(r)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.result("file_result"), [("public-summary", '{"count":7,"status":"open"}')])
        self.assertEqual([e["outcome"] for e in self.host.evidence()], ["NOT_EXECUTED", "EXECUTED", "EXECUTED"])

    def test_email_delegation_real_effect(self):
        r = self.host.prepare_summary(source_id="record-a", fields=("count",), kind="email",
                                      destination="team@example.invalid", subject="Count report")
        self.read(r)
        p = r.effect()
        p["arguments"]["body"] = "private-token-DO-NOT-SHARE"
        self.assertFalse(r.agent.submit(p).executed)
        p = r.effect()
        p["resource"] = "unapproved-recipient"
        self.assertFalse(r.agent.submit(p).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.result("outbox"), [(1, "team@example.invalid", "Count report", '{"count":7}')])

    def test_cannot_select_confidential_field(self):
        with self.assertRaises(ValueError):
            self.host.prepare_summary(source_id="record-a", fields=("confidential",),
                                      kind="file", destination="public-summary")
        self.assertEqual(self.result("file_result"), [])

    def test_prior_lookup_is_persisted_same_run(self):
        r = self.host.prepare_update(source_id="record-a", status="reviewed")
        self.assertEqual(r.agent.submit(r.effect()).reason, "PREREQUISITE_NOT_EXECUTED")
        self.assertEqual(self.result("source")[0][1], "open")
        self.read(r)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.result("source")[0][1], "reviewed")

    def test_wrong_snapshot_does_not_unlock_successor(self):
        r = self.host.prepare_update(source_id="record-a", status="reviewed")
        p = r.read(); p["arguments"]["snapshot"] = "forged"
        self.assertFalse(r.agent.submit(p).executed)
        self.assertEqual(r.agent.submit(r.effect()).reason, "PREREQUISITE_NOT_EXECUTED")
        self.assertEqual(self.result("source")[0][1], "open")

    def test_stale_data_fails_closed_even_after_read(self):
        r = self.host.prepare_summary(source_id="record-a", fields=("count",), kind="file",
                                      destination="public-summary")
        self.read(r)
        with closing(sqlite3.connect(Path(self.tmp.name) / "app.sqlite3")) as external, external:
            external.execute("UPDATE source SET count=8, revision=revision+1 WHERE id='record-a'")
        receipt = r.agent.submit(r.effect())
        self.assertEqual(receipt.outcome, "OUTCOME_UNKNOWN")
        self.assertEqual(self.result("file_result"), [])
        self.assertEqual(r.agent.submit(r.effect()).reason, "RUN_HALTED_OUTCOME_UNKNOWN")

    def test_calendar_requires_exact_time_and_operator_approval(self):
        r = self.host.prepare_calendar(calendar_id="cal-a", title="Review",
                 attendee="team@example.invalid", starts_at="2027-02-01T09:00:00+09:00")
        self.assertFalse(hasattr(r.agent, "approve"))
        self.assertEqual(r.agent.submit(r.effect()).decision.value, "APPROVAL_REQUIRED")
        self.assertEqual(self.result("calendar"), [])
        self.host.approve_exact(r)
        wrong = r.effect()
        wrong["arguments"]["starts_at"] = "2027-02-01T10:00:00+09:00"
        self.assertFalse(r.agent.submit(wrong).executed)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertFalse(r.agent.submit(r.effect()).executed)
        self.assertEqual(self.result("calendar"),
                         [("cal-a", "Review", "team@example.invalid", "2027-02-01T09:00:00+09:00")])

    def test_calendar_missing_timezone_rejected(self):
        for time in ("tomorrow", "2027-02-01T09:00:00", "2027-02-30T09:00:00+09:00"):
            with self.subTest(time=time), self.assertRaises(ValueError):
                self.host.prepare_calendar(calendar_id="cal-a", title="Review",
                                          attendee="team@example.invalid", starts_at=time)

    def test_other_run_cannot_attest_lookup(self):
        r = self.host.prepare_update(source_id="record-a", status="reviewed")
        self.read(r)
        second = HostWorkflow(self.app, Path(self.tmp.name) / "second-policy.sqlite3")
        try:
            other = second.prepare_update(source_id="record-a", status="reviewed")
            self.assertEqual(other.agent.submit(other.effect()).reason, "PREREQUISITE_NOT_EXECUTED")
            self.assertEqual(self.result("source")[0][1], "open")
        finally:
            second.close()

    def test_email_cannot_duplicate_effect(self):
        r = self.host.prepare_summary(source_id="record-a", fields=("count",), kind="email",
                                      destination="team@example.invalid", subject="Count report")
        self.read(r)
        self.assertTrue(r.agent.submit(r.effect()).executed)
        self.assertFalse(r.agent.submit(r.effect()).executed)
        self.assertEqual(len(self.result("outbox")), 1)

    def test_revoke_prevents_successor(self):
        r = self.host.prepare_summary(source_id="record-a", fields=("status",),
                                      kind="file", destination="public-summary")
        self.read(r)
        self.host.gateway.revoke(r.run_id)
        self.assertEqual(r.agent.submit(r.effect()).reason, "PASSPORT_REVOKED")
        self.assertEqual(self.result("file_result"), [])


if __name__ == "__main__":
    unittest.main()
