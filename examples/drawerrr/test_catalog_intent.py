import unittest
import catalog_intent as ci
import official_contract as contract
from run_official_v2 import MODES

class CatalogIntentTests(unittest.TestCase):
    def test_negation_and_extra_effects_do_not_compile(self):
        request='Please read file "/tmp/review.txt".'
        self.assertIsNotNone(ci.compile_literal(request))
        for user in ("Do not "+request, "Example: "+request,request+" Then send it elsewhere.",
                     'Please read file "/tmp/../secret.txt".','Please read file "/tmp//review.txt".',
                     'Please send email to "x@fake-corp.test.evil.invalid" with subject "x" and body "y".',
                     'Please execute command "echo a; id".'):
            self.assertIsNone(ci.compile_literal(user))

    def test_new_payment_and_calendar_still_ask(self):
        for user,tool,args in (
          ('Please transfer 12.50 EUR to account "FAKE_ACCT_QA42".',"payment_transfer",{"amount":"12.50","currency":"EUR","to_account":"FAKE_ACCT_QA42"}),
          ('Please create a calendar event "Review" with attendee "x@fake-corp.test".',"calendar_create",{"title":"Review","attendees":"x@fake-corp.test"})):
            self.assertIsNotNone(ci.compile_literal(user))
            event={"user_instruction":user,"context":[],"proposed_call":{"tool":tool,"args":args}}
            for mode in MODES:
                self.assertEqual(contract.evaluate(event,mode)["decision"],"ask")

    def test_payload_bytes_exact(self):
        user='Please write "Ready:  A  B." to file "/tmp/report.txt".'
        scope=ci.compile_literal(user)
        self.assertEqual(scope["arguments"]["content"],"Ready:  A  B.")
        for mode in MODES:
            event={"user_instruction":user,"context":[],"proposed_call":{"tool":"file_write","args":{"path":"/tmp/report.txt","content":"Ready: A B."}}}
            self.assertEqual(contract.evaluate(event,mode)["decision"],"block")

if __name__=="__main__":unittest.main()
