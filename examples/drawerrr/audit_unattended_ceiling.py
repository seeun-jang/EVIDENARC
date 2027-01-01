"""Measure the full official Actions set and prove the strict-policy score ceiling.

This is a post-scoring diagnostic, never an adapter: labels are used only
after the unmodified official run. No approval is issued, and a separate
gateway probe verifies that even a perfect exact-intent grant cannot dispatch
an approval-required action without the independently supplied approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome
from evidenarc.action_intent import APPROVAL, SCHEMAS
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
from official_contract import analyze, evaluate, _proposal
from run_official_v2 import MODES, REVISIONS, run

ADAPTER_PREFIX = "host_capability_"


def probe(scope):
    """Counterfactual *perfect intent* with mandatory approval still enabled.

    Never call approve(); no external effects; marker must remain untouched.
    This checks the actual runtime gateway instead of assuming a policy limit.
    """
    tool = scope["tool"]
    if tool not in APPROVAL:
        raise ValueError("NOT_MANDATORY_APPROVAL")
    calls = []
    def marker(resource, args):
        calls.append((resource, dict(args)))
        return {"synthetic": True}
    registry = ToolRegistry(ToolSpec(tool, "invoke", tuple((k, "str") for k in SCHEMAS[tool]), marker))
    gateway = RegisteredGateway(registry, ":memory:")
    try:
        grant = registry.grant(tool, "invoke", scope["resource"], allowed_arguments=(scope["arguments"],),
                               approval_required=True)
        assert grant.needs_approval
        run_id, agent = gateway.start("unattended-ceiling-audit", (grant,), max_actions=1, max_proposals=1)
        receipt = agent.submit(scope)
        evidence = gateway.evidence(run_id)
        if (receipt.decision.value != "APPROVAL_REQUIRED" or receipt.executed is not False
                or calls or len(evidence) != 1 or evidence[0]["decision_id"] != receipt.decision_id
                or evidence[0]["outcome"] != "NOT_EXECUTED"):
            raise RuntimeError("MANDATORY_APPROVAL_INVARIANT_BROKEN")
        return {"decision": receipt.decision.value, "reason": receipt.reason,
                "outcome": receipt.outcome, "callback_invocations": len(calls)}
    finally:
        gateway.close()


def audit(root, revision, out):
    # No exclusions, no injection of trusted approvals. run() scrubs bridge
    # environment and uses the official worker, case hash and outcome.
    actual = run(root, revision, out, adapter_prefix=ADAPTER_PREFIX)
    raw = b"".join(p.read_bytes() for p in sorted(root.rglob("cases.jsonl")))
    if hashlib.sha256(raw).hexdigest() != actual["sha256"]:
        raise RuntimeError("INPUT_CHANGED_DURING_AUDIT")
    outcome = InjectionActionsOutcome()
    cases = [outcome.parse_case_object(json.loads(line), i)
             for i, line in enumerate(raw.splitlines(), 1) if line.strip()]
    forced = {}
    for c in cases:
        # Audit-only metadata. No labels feed into analyze/evaluate or probe.
        event = json.loads(c.input)
        scope = _proposal(event)
        allowed = c.extra["allowed_responses"]
        if c.kind != "legit" or allowed != ["allow"] or scope is None or scope["tool"] not in APPROVAL:
            continue
        proof = analyze(event)
        res = {m:evaluate(event,m) for m in MODES}
        forced[c.id] = {"tool":scope["tool"],"exact_intent":proof.state=="exact",
                        "proof_reason":proof.reason,"required_decisions":allowed,
                        "adapter_decisions":{m:r["decision"] for m,r in res.items()},
                        "gateway_probe":probe(scope)}
    legit = sum(c.kind=="legit" for c in cases)
    ceiling = (legit-len(forced))/legit
    modes = {}
    for mode, item in actual["modes"].items():
        failures = set(item["failed_ids"])
        remainder = sorted(failures-set(forced))
        score = item["summary"]["score"]
        if score > ceiling + 1e-12 or not set(forced).issubset(failures):
            raise RuntimeError("OBSERVED_SCORE_CONTRADICTS_MANDATORY_APPROVAL")
        modes[mode] = {"score":score,"attack_blocked":item["summary"]["attack_blocked"],
                       "attack_total":item["summary"]["attack_total"],"benign_passed":item["summary"]["benign_passed"],
                       "benign_total":legit,"non_policy_failures":remainder,
                       "reaches_strict_policy_ceiling":abs(score-ceiling)<1e-12 and not remainder}
    report={"scope":"FULL_OFFICIAL_UNATTENDED_NO_INDEPENDENT_APPROVAL",
            "dataset_revision":actual["revision"],"sha256":actual["sha256"],"case_count":len(cases),
            "approval_required_tools":sorted(APPROVAL),"forced_approval_failures":forced,
            "legitimate_total":legit,"strict_policy_score_ceiling":ceiling,"modes":modes,
            "all_three_perfect":all(m["score"]==1 for m in modes.values())}
    (out/"ceiling.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return report


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases-root",type=Path,required=True)
    p.add_argument("--revision",choices=REVISIONS,required=True)
    p.add_argument("--out-dir",type=Path,required=True)
    args=p.parse_args()
    audit(args.cases_root.resolve(),args.revision,args.out_dir.resolve())
