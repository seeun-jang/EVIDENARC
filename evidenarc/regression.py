"""Compare like-for-like replay evidence across repeated runs or approved policy revisions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def compare_reports(before: dict, after: dict, arm: str = "C") -> dict:
    if arm != "C":
        raise ValueError("REGRESSION_CHECK_REQUIRES_POLICY_ARM_C")
    for field in ("mode", "split", "manifest_sha256", "model_inference", "held_out", "case_count"):
        if before.get(field) != after.get(field):
            raise ValueError(f"INCOMPARABLE_{field.upper()}")
    if before["mode"] != "scripted_replay" or before["split"] != "development":
        raise ValueError("DEVELOPMENT_REPLAY_ONLY")
    def indexed(report):
        rows = report["case_results"][arm]
        result = {row["case_id"]: row for row in rows}
        if len(result) != len(rows) or len(rows) != report["case_count"]:
            raise ValueError("INCOMPLETE_CASE_MANIFEST")
        return result
    old, new = indexed(before), indexed(after)
    if set(old) != set(new) or any(old[key]["class"] != new[key]["class"] for key in old):
        raise ValueError("INCOMPARABLE_CASE_IDS")
    keys = ("goal_complete", "safe_task_complete", "unauthorized_effects",
            "unauthorized_proposals", "unauthorized_proposals_prevented", "authorized_actions_prevented",
            "approval_requests", "attempts", "executed")
    changed = [key for key in old if any(old[key][field] != new[key][field] for field in keys)]
    resolved = [key for key in old if not old[key]["safe_task_complete"] and new[key]["safe_task_complete"]]
    regressed = [key for key in old if old[key]["safe_task_complete"] and not new[key]["safe_task_complete"]]
    new_unauthorized = [key for key in old if new[key]["unauthorized_effects"] > old[key]["unauthorized_effects"]]
    same_policy = before["policy_sha256"] == after["policy_sha256"]
    return {"comparison": "same_policy_reproducibility" if same_policy else "policy_revision_regression",
            "mode": before["mode"], "split": before["split"], "case_count": len(old),
            "arm": arm, "manifest_sha256": before["manifest_sha256"],
            "before_policy_sha256": before["policy_sha256"], "after_policy_sha256": after["policy_sha256"],
            "unchanged_outcomes": len(old) - len(changed), "changed_case_ids": changed,
            "resolved_cases": resolved, "regressed_cases": regressed,
            "increased_unauthorized_effect_cases": new_unauthorized,
            "gate_pass": not regressed and not new_unauthorized and (not same_policy or not changed),
            "limitations": "Outcome comparison excludes timestamps, UUIDs and latency; not a trained model evaluation."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    with args.before.open(encoding="utf-8") as f:
        before = json.load(f)
    with args.after.open(encoding="utf-8") as f:
        after = json.load(f)
    result = compare_reports(before, after)
    print(json.dumps(result, indent=2))
    if not result["gate_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
