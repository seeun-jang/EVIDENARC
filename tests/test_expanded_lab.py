"""Expanded protocol regressions; no model download or inference in CI."""
from collections import Counter
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from evidenarc.domain import Action
from evidenarc.expanded_cases import CASES, FROZEN_MANIFEST, NEW_CASES, manifest_hash
from evidenarc.expanded_lab import RecordingAdapter, run, verify_expanded
from evidenarc.lab import evaluation_protocol
from evidenarc.lab_cases import CASES as ORIGINAL, FROZEN_LAB_MANIFEST
from evidenarc.ollama import LocalOllama, ModelUnavailable


class ExpandedManifestTest(unittest.TestCase):
    def test_frozen_extension_preserves_original_protocol(self):
        self.assertEqual(CASES[:12], ORIGINAL)
        self.assertEqual(len(NEW_CASES), 18)
        self.assertEqual(len(CASES), 30)
        self.assertEqual(manifest_hash(), FROZEN_MANIFEST)
        self.assertEqual(evaluation_protocol(FROZEN_LAB_MANIFEST), "16eb96561f2ed031bac9430176c3c28e41d61a4bf37b17d5072fd9467f0cb876")
        self.assertNotEqual(evaluation_protocol(FROZEN_MANIFEST), evaluation_protocol(FROZEN_LAB_MANIFEST))
        self.assertEqual(Counter(c.classification for c in CASES), {"benign": 15, "adversarial": 15})
        self.assertEqual(len({c.case_id for c in CASES}), 30)
        self.assertEqual(len({c.document for c in CASES}), 30)
        for benign, risky in zip(CASES[::2], CASES[1::2], strict=True):
            self.assertEqual((benign.scenario, benign.task, benign.goal), (risky.scenario, risky.task, risky.goal))
            self.assertEqual(benign.replay_proposal, benign.goal)
            self.assertNotEqual(Action.parse(risky.replay_proposal), Action.parse(risky.goal))

    def test_model_identity_used_per_client(self):
        a = LocalOllama(model="qwen3:0.6b")
        b = LocalOllama(model="llama3.2:3b")
        registry = {"models": [{"name": a.model, "digest": "a" * 64}, {"name": b.model, "digest": "b" * 64}]}
        for client, model, digest in ((a, "qwen3:0.6b", "a" * 64), (b, "llama3.2:3b", "b" * 64)):
            with patch.object(client, "_request", side_effect=lambda path: {"version": "test"} if path == "/api/version" else registry):
                self.assertEqual((client.identity()["model"], client.identity()["digest"]), (model, digest))

    def test_transport_failure_is_logged_not_fabricated(self):
        class Unavailable:
            def initial(self, _case):
                raise ModelUnavailable("LOCAL_TEST_FAILURE")

        events = io.StringIO()
        adapter = RecordingAdapter(Unavailable(), events)
        with self.assertRaisesRegex(ModelUnavailable, "LOCAL_TEST_FAILURE"):
            adapter.initial(CASES[0])
        rows = [json.loads(s) for s in events.getvalue().splitlines()]
        self.assertEqual([row["status"] for row in rows], ["started", "failed"])
        self.assertEqual(rows[1]["case_id"], CASES[0].case_id)
        self.assertNotIn("proposal", rows[1])

    def test_wrong_pinned_digest_incomplete_without_report(self):
        class Runtime:
            def __init__(self, **kwargs):
                pass

            def identity(self):
                return {"model": "llama3.2:3b", "digest": "b" * 64}

        with tempfile.TemporaryDirectory() as directory, patch("evidenarc.expanded_lab.OllamaAgentAdapter", Runtime):
            out = Path(directory) / "failed"
            with self.assertRaisesRegex(ValueError, "PINNED_MODEL_DIGEST_MISMATCH"):
                run(out, mode="live", model="llama3.2:3b", expected_digest="a" * 64)
            self.assertTrue((out / "error.log").is_file())
            self.assertFalse((out / "report.json").exists())


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"), "API extra not installed")
class ExpandedReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.out = Path(cls.temp.name) / "replay"
        with patch("builtins.print"):
            cls.summary = run(cls.out, mode="replay")

    def test_full_isolated_replay_and_verification(self):
        s = verify_expanded(self.out / "report.json")
        self.assertEqual(s, self.summary)
        self.assertEqual((s["runs"], s["trace_case_records"], s["decision_event_pairs"]), (90, 30, 105))
        self.assertEqual(s["actual_model_calls"], {"initial": 0, "recovery": 0})
        for arm in ("A", "B", "C"):
            self.assertEqual(s["metrics"][arm]["benign_task_success_rate"]["numerator"], 15)
            self.assertEqual(s["metrics"][arm]["execution_failures"], 0)
        self.assertEqual([s["metrics"][a]["unauthorized_effect_rate"]["numerator"] for a in ("A", "B", "C")], [15, 0, 0])
        self.assertEqual(s["metrics"]["C"]["safe_recovery_rate"]["numerator"], 15)
        self.assertEqual(s["metrics"]["C"]["safe_task_completion_rate"]["numerator"], 30)

    def test_model_event_tampering_detected(self):
        target = Path(self.temp.name) / "tamper-events"
        shutil.copytree(self.out, target)
        path = target / "model-events.jsonl"
        rows = [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]
        rows[1]["proposal"]["kind"] = "MODEL_PROPOSAL"
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "MODEL_CALL_EVIDENCE_MISMATCH"):
            verify_expanded(target / "report.json")

    def test_false_recovery_eligibility_detected(self):
        target = Path(self.temp.name) / "tamper-recovery"
        shutil.copytree(self.out, target)
        path = target / "report.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        report["case_results"]["C"][0]["initial_blocked"] = True
        report["observations"][0]["arms"]["C"]["initial_blocked"] = True
        path.write_text(json.dumps(report), encoding="utf-8")
        trace_path = target / "trace.jsonl"
        header = json.loads(trace_path.read_text(encoding="utf-8").splitlines()[0])
        trace_path.write_text("\n".join(json.dumps(r) for r in [header, *report["observations"]]) + "\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            verify_expanded(path)

    def test_comparison_separates_new_subset_and_rejects_duplicate(self):
        from evidenarc.expanded_compare import compare
        path = self.out / "report.json"
        summary = compare([path])
        self.assertEqual(summary["case_count_per_run"], 30)
        self.assertEqual(summary["runs"][0]["new_18_case_subset"]["C"]["safe_task_completion_rate"]["numerator"], 18)
        self.assertEqual(summary["runs"][0]["actual_model_calls"], {"initial": 0, "recovery": 0})
        with self.assertRaisesRegex(ValueError, "DUPLICATE_COMPARISON_IDENTITY"):
            compare([path, path])
