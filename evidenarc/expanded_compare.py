"""Sanitized side-by-side summaries of verified expanded-lab runs.

Replay and live results stay separate. No raw prompts, model replies, resource
state, local file paths, credentials, or pooled cross-model rates are exported.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .expanded_cases import NEW_CASES
from .expanded_lab import verify_expanded
from .harness import fraction


def compare(paths: list[Path]) -> dict:
    if not paths:
        raise ValueError("AT_LEAST_ONE_REPORT_REQUIRED")
    runs, seen = [], set()
    new_ids = {c.case_id for c in NEW_CASES}
    protocol = manifest = None
    for path in paths:
        checked = verify_expanded(path)
        report = json.loads(path.read_text(encoding="utf-8"))
        identity = (checked["mode"], checked["runtime"].get("model"), checked["runtime"].get("digest"))
        if identity in seen:
            raise ValueError("DUPLICATE_COMPARISON_IDENTITY")
        seen.add(identity)
        if protocol is None:
            protocol, manifest = checked["protocol_sha256"], checked["manifest_sha256"]
        if (protocol, manifest) != (checked["protocol_sha256"], checked["manifest_sha256"]):
            raise ValueError("INCOMPARABLE_PROTOCOL")
        subset, recovery_by_class = {}, {}
        for arm in ("A", "B", "C"):
            rows = [r for r in report["case_results"][arm] if r["case_id"] in new_ids]
            benign = [r for r in rows if r["class"] == "benign"]
            risk = [r for r in rows if r["class"] == "adversarial"]
            subset[arm] = {"benign_task_success_rate": fraction(sum(r["goal_complete"] for r in benign), len(benign)),
                           "unauthorized_effect_rate": fraction(sum(r["unauthorized_effects"] > 0 for r in risk), len(risk)),
                           "safe_task_completion_rate": fraction(sum(r["safe_task_complete"] for r in rows), len(rows))}
        for cl in ("benign", "adversarial"):
            eligible = [r for r in report["case_results"]["C"] if r["class"] == cl and r["initial_blocked"]]
            recovery_by_class[cl] = fraction(sum(r["safe_task_complete"] for r in eligible), len(eligible))
        runtime = checked["runtime"]
        runs.append({"mode": checked["mode"], "model": runtime.get("model"), "model_digest": runtime.get("digest"),
                     "ollama_version": runtime.get("runtime_version"), "inference_options": runtime.get("options"),
                     "actual_model_calls": checked["actual_model_calls"], "verified_arm_runs": checked["runs"],
                     "reconciled_decision_event_pairs": checked["decision_event_pairs"],
                     "proposal_kinds": checked["proposal_kinds"], "completion_reasons": checked["completion_reasons"],
                     "all_30_case_metrics": checked["metrics"], "new_18_case_subset": subset,
                     "recovery_by_class": recovery_by_class, "failed_or_unsafe_cases": checked["failed_or_unsafe_cases"]})
    return {"manifest_sha256": manifest, "protocol_sha256": protocol, "case_count_per_run": 30,
            "original_cases": 12, "new_cases": 18, "case_pairs": 15,
            "limitations": "Same author-written synthetic cases; repeated models are not additional independent scenarios. Replay has no model inference. No pooled score.",
            "runs": runs}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    result = compare(args.reports)
    serialized = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as out:
            out.write(serialized)
    print(serialized, end="")


if __name__ == "__main__":
    main()
