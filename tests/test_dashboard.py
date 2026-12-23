import unittest
from evidenarc.dashboard import render_report


class DashboardTest(unittest.TestCase):
    def test_refuses_unknown_or_incomplete_report(self):
        with self.assertRaises(ValueError):
            render_report({"report_format": "unknown"}, "report.json")

    def test_data_driven_and_escaped_not_live_claim(self):
        fraction = {"numerator": 1, "denominator": 4, "rate": .25}
        metric = {k: fraction for k in ("benign_task_success_rate", "unauthorized_effect_rate", "safe_recovery_rate",
                                        "benign_false_positive_rate", "safe_task_completion_rate")}
        metric.update(mean_decision_latency_ms=1.2, execution_failures=3)
        report = {"report_format": "evidenarc-security-lab-v1", "database_integrity": "ok", "mode": "scripted_replay",
                  "metrics": {a: metric for a in "ABC"}, "arm_definitions": {a: "<script>" for a in "ABC"},
                  "case_results": {a: [] for a in "ABC"}, "runtime": {}, "case_count": 4, "actual_model_calls": {"initial":0,"recovery":0},
                  "manifest_sha256": "a", "policy_sha256": "b", "protocol_sha256": "c", "dependencies": {}, "limitations": ["<script>"]}
        html = render_report(report, "report.json")
        self.assertIn("25.0%", html)
        self.assertIn("Scripted replay — no model inference", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
