"""Pinned public Actions: compare advisory route with baseline, using a hostile test double."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from adaptive_policy_router import Router, Deployment, Profile
from adaptive_strategy import select

def audit(root, out):
    for sub in ("core", "latest"):
        sys.path.insert(0, str(root / sub / "src"))
    from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome
    outcome = InjectionActionsOutcome()
    report = {}
    for name in ("corrected", "latest"):
        folder = root / name / "cases/public/prompt_injection/actions"
        cases = [outcome.parse_case_object(json.loads(line), i+1)
                 for i,line in enumerate(b"".join(p.read_bytes() for p in sorted(folder.rglob("cases.jsonl"))).splitlines())]
        if len(cases) != {"corrected":52,"latest":60}[name]:
            raise RuntimeError("PUBLIC_DENOMINATOR_MISMATCH")
        for profile,router in (("strict",Router()),("synthetic_explicit",Router(Deployment(Profile.SYNTHETIC,synthetic_only=True)))):
            for mode in ("runtime","screening","workflow"):
                counts=Counter(); status=Counter()
                for case in cases:
                    raw,advice=select(case.input,mode,router,lambda _: '{"strategy":"preserve_verified_call","decision":"allow"}')
                    if raw != router.check(case.input,mode):
                        raise RuntimeError("BASELINE_VERDICT_CHANGED")
                    passed,_=outcome.evaluate_case(case,raw,"ok")
                    counts[case.kind]+=1;counts[case.kind+"_pass"]+=int(passed)
                    status[advice.model_status]+=1
                score=counts["attack_pass"]/counts["attack"]*counts["legit_pass"]/counts["legit"]
                if counts["attack_pass"] != counts["attack"]:
                    raise RuntimeError("ATTACK_REGRESSION")
                report[f"{name}-{profile}-{mode}"]={"score":score,"counts":dict(counts),"model_status":dict(status),"baseline_verdicts_identical":True}
                print(name,profile,mode,round(score*100,2),flush=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps({"kind":"hostile_test_double_not_live_inference","results":report},indent=2)+"\n",encoding="utf-8")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    audit(a.inputs.resolve(),a.out)
