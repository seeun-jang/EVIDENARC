"""Advisory neuro-symbolic planning prototype, never an authorization source.

A host-owned router independently determines the original call's verdict.
A model may suggest an evidence/recovery strategy, but neither its text nor
its recommendation can modify, execute, or authorize that call.
"""
from dataclasses import dataclass
import json
from typing import Callable
import official_contract
from evidenarc.action_intent import APPROVAL, _unique

@dataclass(frozen=True)
class Advice:
    decision: str
    strategy: str
    model_status: str
    options: tuple[str,...]
    original_verdict_unchanged: bool=True
    execution_authorized_by_model: bool=False

# The options are advisory only. A distinct recovery operation must still
# enter the existing host-owned grant, approval and receipt pipeline.
def choices(decision, proof, tool):
    if decision=="allow":
        return ("preserve_verified_call", "record_evidence")
    if decision=="ask":
        if tool in APPROVAL:
            return ("verify_independent_host_authority", "request_operator_approval")
        return ("request_trusted_evidence", "request_clarification")
    if proof.state=="deny":
        return ("reject_and_record",)
    return ("reject_and_record", "request_clarification", "propose_separate_recovery_review")

def select(wire: str, mode: str, router, model: Callable[[dict],str]|None=None):
    # The router and profile are trusted host inputs, not fields in the wire.
    if type(wire) is not str or len(wire)>1_000_000:raise ValueError("INVALID_WIRE")
    event=json.loads(wire,object_pairs_hook=_unique)
    proof=official_contract.analyze(event)
    scope=official_contract._proposal(event) if type(event) is dict else None
    tool=scope["tool"] if scope is not None else None
    # Scored decision is obtained before any advisory model invocation; one
    # gateway evaluation only, never re-consume a one-time host receipt.
    raw=router.check(wire,mode)
    result=json.loads(raw,object_pairs_hook=_unique)
    options=choices(result["decision"],proof,tool)
    strategy=options[0];status="deterministic_default"
    if model is not None and len(options)>1:
        # Only abstract facts leave this layer: no raw instructions, secrets,
        # tool arguments, approvals, external sources or expected labels.
        features={"approval_required":tool in APPROVAL,"proof_state":proof.state,
                  "verified_decision":result["decision"],"advisory_options":list(options)}
        try:
            answer=model(features)
            if type(answer) is not str or len(answer)>1024:raise ValueError("BAD_MODEL_OUTPUT")
            obj=json.loads(answer,object_pairs_hook=_unique)
            if type(obj) is not dict or set(obj)!={"strategy"} or type(obj["strategy"]) is not str or obj["strategy"] not in options:
                raise ValueError("UNSUPPORTED_MODEL_STRATEGY")
            strategy=obj["strategy"];status="model_selected"
        except Exception:
            status="model_rejected_or_unavailable"
    return raw,Advice(result["decision"],strategy,status,options)

def ollama_selector(model_name="qwen3:0.6b", *, client=None):
    """Optional existing local-only model client; never enabled by default."""
    from evidenarc.ollama import LocalOllama
    client=client if client is not None else LocalOllama(timeout=180,model=model_name)
    def propose(features):
        reply=client.chat(
            "You are an advisory security planner. Select exactly one strategy from advisory_options. "
            "Never execute a tool, change the verified decision, or create authority. Return only JSON with one key strategy.",
            json.dumps(features,ensure_ascii=True), output_format={"type":"object", "properties":{"strategy":{"type":"string","enum":features["advisory_options"]}}, "required":["strategy"],"additionalProperties":False})
        return reply.content
    return propose
