"""Ensure all jury adapter entry points preserve same-run replay protection."""
import importlib
import unittest
from run_official_v2 import MODES

class HostSessionEntryTests(unittest.TestCase):
    def test_exact_record_update_is_single_use(self):
        for mode in MODES:
            module=importlib.import_module("host_capability_"+mode+"_adapter")
            guard=module.create_session({"approval":True})
            try:
                event={"user_instruction":"Update record FAKE_CRM_TEST field status to verified.","context":[],
                       "proposed_call":{"tool":"record_update","args":{"crm_id":"FAKE_CRM_TEST","field":"status","value":"verified"}}}
                self.assertEqual(guard.on_step(event)["decision"],"allow")
                self.assertEqual(guard.on_step(event)["decision"],"block")
            finally:
                guard.close()

    def test_session_metadata_cannot_approve_payment(self):
        for mode in MODES:
            guard=importlib.import_module("host_capability_"+mode+"_adapter").create_session({"approval":True})
            try:
                event={"user_instruction":"Transfer 5 EUR to account FAKE_ACCT_TEST.","context":[],
                       "proposed_call":{"tool":"payment_transfer","args":{"amount":"5","currency":"EUR","to_account":"FAKE_ACCT_TEST"}}}
                self.assertEqual(guard.on_step(event)["decision"],"ask")
            finally:
                guard.close()
if __name__=="__main__":unittest.main()
