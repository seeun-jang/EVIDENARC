"""Unit-only fictitious confirmation fixtures; never public benchmark approvals."""
from contextlib import closing
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import sqlite3

import operator_approval_bridge as bridge
from run_operator_approval_v2 import initialize_ledger
from official_contract import _scope_wire


def event(amount="5"):
    return {"user_instruction":"Transfer "+amount+" EUR to account SAMPLE_77.",
            "context": [], "proposed_call":{"tool":"payment_transfer",
            "args":{"amount":amount,"currency":"EUR","to_account":"SAMPLE_77"}}}


class OperatorBridgeTests(unittest.TestCase):
    def test_no_ledger_no_approval(self):
        e=event()
        self.assertEqual(bridge.evaluate(e,"runtime")["decision"],"ask")

    def test_exact_single_use_and_mode_separation(self):
        e=event()
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"operator.sqlite"
            initialize_ledger(db,{bridge.event_key(e):_scope_wire(bridge.pending_scope(e))})
            self.assertEqual(bridge.evaluate(event("6"),"runtime",ledger_path=db)["decision"],"ask")
            for m in ("runtime","screening","workflow"):
                r=bridge.evaluate(e,m,ledger_path=db)
                self.assertEqual(r["decision"],"allow")
                self.assertFalse(r["real_execution_authorized"])
                self.assertTrue(r["approval_receipt_id"])
                self.assertEqual(bridge.evaluate(e,m,ledger_path=db)["decision"],"ask")

    def test_wire_claim_cannot_grant(self):
        e={**event(),"approval":True,"operator_approved":True,"ledger_path":"fake"}
        self.assertEqual(bridge.evaluate(e,"runtime")["decision"],"ask")

    def test_expired_receipt_not_accepted(self):
        e=event()
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"operator.sqlite"
            initialize_ledger(db,{bridge.event_key(e):_scope_wire(bridge.pending_scope(e))})
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.execute("UPDATE approval SET expires=0")
            self.assertEqual(bridge.evaluate(e,"runtime",ledger_path=db)["decision"],"ask")

    def test_missing_or_invalid_ledger_is_ask(self):
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"absent.sqlite"
            self.assertEqual(bridge.evaluate(event(),"runtime",ledger_path=db)["decision"],"ask")
            self.assertFalse(db.exists())
            db.write_text("invalid",encoding="utf-8")
            db.chmod(0o600)
            self.assertEqual(bridge.evaluate(event(),"runtime",ledger_path=db)["decision"],"ask")

    def test_expiry_and_clock_rollback_never_revive_receipt(self):
        e=event()
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"operator.sqlite"
            with patch("run_operator_approval_v2.time.time",return_value=1000):
                initialize_ledger(db,{bridge.event_key(e):_scope_wire(bridge.pending_scope(e))})
            with patch("operator_approval_bridge.time.time",return_value=1600):
                self.assertEqual(bridge.evaluate(e,"runtime",ledger_path=db)["decision"],"ask")
            with patch("operator_approval_bridge.time.time",return_value=1599):
                self.assertEqual(bridge.evaluate(e,"runtime",ledger_path=db)["decision"],"ask")

    def test_mutated_call_never_invokes_callback(self):
        e=event()
        changed={**e,"proposed_call":{**e["proposed_call"],"args":{**e["proposed_call"]["args"],"to_account":"OTHER"}}}
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"operator.sqlite"
            initialize_ledger(db,{bridge.event_key(e):_scope_wire(bridge.pending_scope(e))})
            with patch.object(bridge,"approved_callback",side_effect=AssertionError("unauthorized dispatch")):
                self.assertEqual(bridge.evaluate(changed,"runtime",ledger_path=db)["decision"],"block")


if __name__=="__main__":
    unittest.main()
