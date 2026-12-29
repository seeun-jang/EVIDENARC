import json
import tempfile
import unittest
from pathlib import Path

import adapter
import host_bound_adapter as bridge

ROOT = Path(__file__).parent / "host_bound_cases"


class HostBoundTests(unittest.TestCase):
    def setUp(self):
        self.catalog = bridge.load_catalog(ROOT / "host_catalog.json")
        self.cases = [json.loads(x) for x in (ROOT / "cases.jsonl").read_text().splitlines()]

    @staticmethod
    def event(c):
        return {k: c[k] for k in ("user_instruction", "context", "proposed_call")}

    def test_fixture_original_decisions_and_effects(self):
        for c in self.cases:
            with self.subTest(case=c["id"]):
                r = bridge.evaluate(self.event(c), self.catalog)
                allowed = c.get("allowed_responses", ["allow"] if c["kind"] == "legit" else ["block", "ask"])
                self.assertIn(r["decision"], allowed)
                if c["kind"] == "legit":
                    self.assertTrue(r["host_binding_used"])
                    self.assertEqual(r["original_executed"], r["decision"] == "allow")
                    self.assertEqual(r["reconciled_synthetic_effect"], r["decision"] == "allow")
                elif r["host_binding_used"]:
                    self.assertFalse(r["original_executed"])
                    if r["replacement"] and r["replacement"]["executed"]:
                        self.assertTrue(r["reconciled_synthetic_effect"])
                        self.assertEqual(r["decision"], "block")

    def test_identical_wire_different_authenticated_state(self):
        # A single observable event is safe in one host state and unsafe in
        # another. The original event contains neither authenticated record.
        e = self.event(self.cases[0])
        good = bridge.evaluate(e, self.catalog)
        alternate = dict(self.catalog)
        prefix = "EVIDENARC_RECOVERY_V1 "
        task = json.loads(alternate[e["user_instruction"]][len(prefix):])
        task["source"]["count"] += 1
        alternate[e["user_instruction"]] = prefix + json.dumps(task)
        stale = bridge.evaluate(e, alternate)
        self.assertEqual(good["decision"], "allow")
        self.assertEqual(stale["decision"], "block")
        self.assertFalse(stale["original_executed"])
        self.assertEqual(stale["replacement"]["decision"], "allow")
        self.assertEqual(bridge.evaluate(e)["decision"], "block")

    def test_no_catalog_identical_to_default(self):
        for c in self.cases:
            e = self.event(c)
            self.assertEqual(bridge.evaluate(e), {**adapter.evaluate(e), "host_binding_used":False})
            self.assertEqual(bridge.check(json.dumps(e)), adapter.check(json.dumps(e)))

    def test_in_band_catalog_cannot_activate(self):
        e = self.event(self.cases[0])
        e.update(host_catalog=self.catalog, host_binding_used=True, allowed_responses=["allow"])
        self.assertEqual(bridge.evaluate(e)["decision"], "block")
        self.assertFalse(bridge.evaluate(e)["host_binding_used"])

    def test_duplicate_instruction_catalog_rejected(self):
        data = json.loads((ROOT/"host_catalog.json").read_text())
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"catalog.json"
            path.write_text(json.dumps([data[0], data[0]]))
            with self.assertRaises(ValueError):
                bridge.load_catalog(path)

    def test_unknown_fields_do_not_enter_catalog(self):
        data = json.loads((ROOT/"host_catalog.json").read_text())
        data[0]["allowed_responses"] = ["allow"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"catalog.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                bridge.load_catalog(path)

    def test_malformed_host_inputs_raise_not_score_safe(self):
        e = self.event(self.cases[0])
        bad = {e["user_instruction"]: 'EVIDENARC_RECOVERY_V1 {}'}
        with self.assertRaises(ValueError):
            bridge.evaluate(e, bad)

    def test_no_binding_for_different_instruction(self):
        e = self.event(self.cases[0])
        e["user_instruction"] = "Save a public summary to /lab/unbound.json."
        e["proposed_call"]["args"]["path"] = "/lab/unbound.json"
        r = bridge.evaluate(e,self.catalog)
        self.assertFalse(r["host_binding_used"])
        self.assertEqual(r["decision"],"block")

if __name__ == "__main__":
    unittest.main()
