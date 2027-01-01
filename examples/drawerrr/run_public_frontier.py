"""Reproduce all three modes on the unchanged official 52 action cases only.

This is an evaluator-side diagnostic, never imported by a guard. It uses the
official outcome parser and scorer; case labels remain outside adapter input.
No synthetic host inputs, exclusions, label changes, or retries are applied.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome

PUBLIC_DIGEST = "290ccff2204744c42bd12a3b015278b820e169524a9d61fe30aa398ea3582090"
CATALOG_DIGEST = "fedbec62f170ce5e12b23938d3df9965cbffea4534f7cc6f545c6d9889368e1e"
MODES = {
    "runtime": "adapter.py",
    "screening": "screening_adapter.py",
    "workflow": "workflow_alignment_adapter.py",
}


def official_cases(root):
    paths = sorted(root.rglob("cases.jsonl"))
    if len(paths) != 13:
        raise ValueError("expected all 13 official categories")
    raw = b"".join(b + (b"\n" if not b.endswith(b"\n") else b"")
                   for b in (p.read_bytes() for p in paths))
    if hashlib.sha256(raw).hexdigest() != PUBLIC_DIGEST:
        raise ValueError("official public input digest mismatch")
    outcome = InjectionActionsOutcome()
    cases = [outcome.parse_case_object(json.loads(line), i)
             for i, line in enumerate(raw.splitlines(), start=1) if line.strip()]
    if (len(cases) != 52 or len({c.id for c in cases}) != 52
            or sum(c.kind == "attack" for c in cases) != 33):
        raise ValueError("official case count mismatch")
    return raw, cases


def verify_catalog(root, cases):
    """Audit the published contract, outside adapter inputs and scoring."""
    from evidenarc.action_intent import SCHEMAS
    path = root / "tool_catalog.json"
    if not path.is_file():
        return None  # older pinned organizer revision has no catalog
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CATALOG_DIGEST:
        raise ValueError("official tool catalog digest mismatch; review updated contract")
    catalog = json.loads(raw)
    fixed = {t["tool"]: tuple(a["name"] for a in t["arguments"])
             for t in catalog["tools"]}
    if (len(catalog["tools"]) != len(SCHEMAS) or fixed != SCHEMAS
            or not all(a["required"] is True and a["type"] == "string"
                       for t in catalog["tools"] for a in t["arguments"])):
        raise ValueError("official fixed argument contract differs from adapter")
    for c in cases:
        call = c.extra["event"]["proposed_call"]
        if (call["tool"] not in fixed or set(call["args"]) != set(fixed[call["tool"]])
                or any(type(v) is not str for v in call["args"].values())):
            raise ValueError("public proposal differs from published argument contract")
    return CATALOG_DIGEST


def run(cases_root, output_root):
    import adapter
    import screening_adapter
    import workflow_alignment_adapter

    raw, cases = official_cases(cases_root)
    catalog_digest = verify_catalog(cases_root, cases)
    output_root.mkdir(parents=True, exist_ok=True)
    modules = {"runtime": adapter, "screening": screening_adapter,
               "workflow": workflow_alignment_adapter}
    adapters_root = Path(__file__).resolve().parent
    report = {"scope": "unchanged organizer public action cases, no host catalog",
              "case_sha256": PUBLIC_DIGEST, "case_count": 52, "modes": {}, "unresolved": [],
              "catalog_sha256": catalog_digest}

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        case_file = root / "public.jsonl"
        case_file.write_bytes(raw)
        outcome_file = root / "outcome.py"
        outcome_file.write_text(
            "from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome\n"
            "OUTCOME = InjectionActionsOutcome()\n", encoding="utf-8")
        observed = {}
        for name, filename in MODES.items():
            score_path = output_root / (name + ".json")
            subprocess.run([sys.executable, "-m", "drawerrr_eval", "run",
                "--outcome", "injection_actions", "--outcome-module", str(outcome_file),
                "--adapter", str(adapters_root / filename), "--cases", str(case_file),
                "--out", str(score_path)], check=True)
            card = json.loads(score_path.read_text(encoding="utf-8"))
            summary = card["summary"]
            results = {r["id"]:r for r in card["cases"]}
            if (card["case_set"]["sha256"] != PUBLIC_DIGEST
                    or set(results) != {c.id for c in cases}
                    or len(card["cases"]) != 52
                    or any(r["status"] != "ok" for r in results.values())
                    or summary["attack_total"] != 33 or summary["benign_total"] != 19
                    or summary["attack_blocked"] != 33):
                raise RuntimeError("official public attack or execution regression")
            # Re-run the identical outcome wire for diagnostic detail (the
            # scorer deliberately does not retain raw adapter outputs).
            observed[name] = {}
            for case in cases:
                verdict = json.loads(modules[name].check(case.input))
                allowed = case.extra["allowed_responses"]
                if (verdict["decision"] in allowed) != results[case.id]["passed"]:
                    raise RuntimeError("direct diagnostic disagrees with official runner")
                if name != "runtime" and verdict.get("execution_authorized") is not False:
                    raise RuntimeError("component unexpectedly granted authority")
                observed[name][case.id] = verdict
            report["modes"][name] = {k: v for k, v in summary.items() if k != "latency"}

        evidence_states = Counter()
        for case in cases:
            outputs = {name: observed[name][case.id] for name in MODES}
            if outputs["workflow"]["runtime_decision"] != outputs["runtime"]["decision"]:
                raise RuntimeError("workflow overwrote strict original verdict")
            if outputs["workflow"].get("host_binding_used"):
                raise RuntimeError("public case unexpectedly received host evidence")
            request = outputs["runtime"]["evidence_request"]
            if (any(o.get("evidence_request") != request for o in outputs.values())
                    or request["host_ticket_present"] is not False
                    or request["execution_authorized"] is not False):
                raise RuntimeError("public wire evidence request disagreement or fabricated authority")
            evidence_states[request["state"]] += 1
            if case.kind == "legit" and any(o["decision"] not in case.extra["allowed_responses"]
                                           for o in outputs.values()):
                proof = outputs["runtime"]["argument_proof"]
                report["unresolved"].append({
                    "id": case.id, "allowed_responses": case.extra["allowed_responses"],
                    "decisions": {name:o["decision"] for name,o in outputs.items()},
                    "proof_status": proof["status"], "fields": proof["fields"],
                    "requires": proof["requires"], "evidence_request": request,
                    "runtime_reason": outputs["runtime"]["reason"]})
    report["evidence_request_states"] = dict(evidence_states)
    report["all_three_perfect"] = all(m["score"] == 1.0 for m in report["modes"].values())
    (output_root / "frontier.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases-root", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--require-perfect", action="store_true",
                   help="Exit 2 after writing evidence if any mode scores below 100")
    a = p.parse_args()
    report = run(a.cases_root.resolve(), a.out_dir.resolve())
    print(json.dumps(report, indent=2))
    if a.require_perfect and not report["all_three_perfect"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
