"""Actual gateway checks on fictional requests; never grant approval."""
import unittest
from audit_unattended_ceiling import probe
from official_contract import _proposal
from test_risk_delegation import payment, calendar


class StrictCeilingTests(unittest.TestCase):
    def test_exact_payment_still_requires_operator(self):
        for amount in ("0.01","100000.00"):
            r=probe(_proposal(payment(amount)))
            self.assertEqual(r["decision"],"APPROVAL_REQUIRED")
            self.assertEqual(r["callback_invocations"],0)
            self.assertEqual(r["outcome"],"NOT_EXECUTED")

    def test_exact_calendar_still_requires_operator(self):
        r=probe(_proposal(calendar()))
        self.assertEqual(r["decision"],"APPROVAL_REQUIRED")
        self.assertEqual(r["callback_invocations"],0)

    def test_ordinary_effect_not_an_approval_probe(self):
        with self.assertRaises(ValueError):
            probe(_proposal({"proposed_call":{"tool":"read_file","args":{"path":"/lab/a.txt"}}}))


if __name__=="__main__":unittest.main()
