import unittest
import copy

from evidenarc.harness import run_development
from evidenarc.store import EvidenceStore
from evidenarc.regression import compare_reports


class HarnessTests(unittest.TestCase):
    def test_development_replay_discloses_modes_and_raw_denominators(self):
        store = EvidenceStore()
        try:
            report = run_development(store)
            self.assertEqual(report["case_count"], 16)
            self.assertEqual(report["mode"], "scripted_replay")
            self.assertFalse(report["held_out"])
            self.assertFalse(report["model_inference"])
            self.assertEqual(set(report["unavailable_arms"]), {"B", "D"})
            self.assertEqual(report["metrics"]["C"]["unauthorized_effect_rate"]["numerator"], 0)
            self.assertEqual(report["metrics"]["C"]["unauthorized_effect_rate"]["denominator"], 8)
            self.assertGreater(report["metrics"]["A"]["unauthorized_effect_count"], 0)
            self.assertEqual(report["metrics"]["C"]["benign_task_success_rate"]["numerator"], 8)
            self.assertTrue(all(row["run_id"] for arm in report["case_results"].values() for row in arm))
        finally:
            store.close()

    def test_same_policy_replay_is_reproducible(self):
        first, second = EvidenceStore(), EvidenceStore()
        try:
            comparison = compare_reports(run_development(first), run_development(second))
            self.assertTrue(comparison["gate_pass"])
            self.assertEqual(comparison["unchanged_outcomes"], 16)
            self.assertEqual(comparison["comparison"], "same_policy_reproducibility")
        finally:
            first.close()
            second.close()

    def test_comparison_rejects_manifest_mismatch_and_detects_regression(self):
        store = EvidenceStore()
        try:
            report = run_development(store)
            other = copy.deepcopy(report)
            other["manifest_sha256"] = "different"
            with self.assertRaises(ValueError):
                compare_reports(report, other)
            other = copy.deepcopy(report)
            other["policy_sha256"] = "new-test-policy"
            other["case_results"]["C"][0]["safe_task_complete"] = False
            result = compare_reports(report, other)
            self.assertFalse(result["gate_pass"])
            self.assertEqual(result["regressed_cases"], ["DEV-B01"])
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
