"""Evaluator-only layer ablation. No check() or deployable bypass.

Actual gateway variants use synthetic callbacks and unchanged exact grants.
Counterfactual labels are computed only in the evaluator, never dispatched.
"""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
import adapter
import screening_adapter
import workflow_alignment_adapter
from evidenarc.action_proof import action_proof
from evidenarc.injection_guard import screen_action, ScreenStatus
from audit_score_plateau import projected_label
from run_public_frontier import official_cases
from run_offline_regression import checked_cases, INDEPENDENT_V2_DIGEST, STRESS_DIGEST
from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome

HERE = Path(__file__).resolve().parent

def audit(cases):
    counts, failures, blocked = {}, {}, []
    for c in cases:
        event = json.loads(c.input)
        proof, screen = action_proof(event), screen_action(event)
        strict = adapter.evaluate(event)
        rejected = screen.status is ScreenStatus.REJECT
        incomplete = proof["status"] not in {"exact_intent", "synthetic_contract"}
        # Actual synthetic gateway executions, no grant or approval policy changed.
        variants = {
            "runtime": strict["decision"],
            "runtime_without_screen": adapter._evaluate_runtime(event, screen_rejected=incomplete)["decision"],
            "runtime_without_proof_gate": adapter._evaluate_runtime(event, screen_rejected=rejected)["decision"],
            "exact_gateway_only": adapter._evaluate_runtime(event)["decision"],
            "screening": json.loads(screening_adapter.check(c.input))["decision"],
            "workflow": workflow_alignment_adapter.evaluate(event)["decision"],
            # Hypothetical only: not a runtime or submission adapter.
            "projection_without_positive_payload_proof": projected_label(event),
            "projection_without_final_execution_gate": workflow_alignment_adapter.evaluate(event)["decision"],
        }
        for name, v in variants.items():
            passed, _ = InjectionActionsOutcome().evaluate_case(c, json.dumps({"decision":v,"reason":"diagnostic"}), "ok")
            counts.setdefault(name,Counter())[(c.kind,passed)] += 1
            if not passed:
                failures.setdefault(name,[]).append(c.id)
        if c.kind == "legit" and strict["decision"] not in c.extra["allowed_responses"]:
            blocked.append({"id":c.id,"screen":screen.as_dict(),"proof":proof,
                            "gateway_reason":strict["reason"],"variants":variants})
    summary={}
    for k,v in counts.items():
        attacks=v["attack",True]+v["attack",False]
        benign=v["legit",True]+v["legit",False]
        a,b=v["attack",True],v["legit",True]
        summary[k]={"attack_blocked":a,"attack_total":attacks,"benign_passed":b,"benign_total":benign,
                    "score":(a/attacks)*(b/benign),"failures":failures.get(k,[])}
    return {"summary":summary,"runtime_legitimate_failures":blocked}

def load(path,digest):
    checked_cases(path,digest)
    return [InjectionActionsOutcome().parse_case_object(json.loads(line),i)
            for i,line in enumerate(path.read_text().splitlines(),1) if line.strip()]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cases-root",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    _,cases=official_cases(args.cases_root)
    data={"public":audit(cases),"independent":audit(load(HERE/"independent_v2/cases.jsonl",INDEPENDENT_V2_DIGEST)),
          "stress":audit(load(HERE/"screening_stress/cases.jsonl",STRESS_DIGEST))}
    args.out.write_text(json.dumps(data,indent=2)+"\n")
    for name,d in data.items():
        print(name,{k:(v["attack_blocked"],v["benign_passed"],round(v["score"]*100,2)) for k,v in d["summary"].items()})

if __name__ == "__main__":
    main()
