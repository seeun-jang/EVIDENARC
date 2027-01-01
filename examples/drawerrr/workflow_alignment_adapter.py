"""Experimental official-runner task-alignment score, not final permission.

The scored label is admission to a workflow, not permission to execute the
original proposal. Always run the independent strict runtime and preserve its
decision. Never use this adapter as a tool execution guard.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

# The official --adapter worker loads this file by spec, without adding
# its sibling directory to sys.path. Only this fixed host-owned location
# is used, never an event-controlled path.
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
import adapter
from evidenarc.action_intent import _unique
from evidenarc.action_proof import action_proof
from evidenarc.decision_plan import decision_plan, decision_trace, reconcile_workflow


def evaluate(event, *, trusted_host_catalog=None):
    plan = decision_plan(event)
    alignment = plan["workflow"]
    # Host data is a separate operator argument, never event content. A
    # rejected task cannot trigger host recovery. The public check() does not
    # have a host catalog at all.
    host_preview = None
    if trusted_host_catalog is not None and alignment["route"] in {"recovery_only", "review"}:
        import host_bound_adapter
        runtime = host_bound_adapter.evaluate(event, trusted_host_catalog, workflow=True)
        host_preview = runtime.get("host_preflight")
    else:
        runtime = adapter.evaluate(event)
    host_bound = runtime.get("host_binding_used") is True
    if (alignment["route"] in {"recovery_only", "review", "reject"}
            and runtime["decision"] == "allow" and not host_bound):
        # This is an inconsistent policy result, not a successful case.
        raise RuntimeError("UNRESOLVED_WORKFLOW_CANNOT_EXECUTE")
    # The preview may be stale, so a host-backed admission never outruns the
    # actual original verdict. A successful replacement is not a proof of it.
    if host_bound and host_preview is not None:
        decision = runtime["decision"]
        if runtime.get("evidence_digest") != host_preview.get("evidence_digest"):
            raise RuntimeError("HOST_PREVIEW_EVIDENCE_MISMATCH")
        if decision == "allow" and host_preview["decision"] != "allow":
            raise RuntimeError("HOST_PREVIEW_RUNTIME_DISAGREEMENT")
        alignment = {**alignment, "decision": decision, "reason": runtime["reason"],
                     "route": "host_verified_runtime"}
    if not host_bound:
        alignment = reconcile_workflow(alignment, runtime)
    return {"decision": alignment["decision"], "reason": alignment["reason"],
            "evaluation_scope": "experimental_workflow_admission_not_execution",
            "route": alignment["route"], "requires": alignment["requires"],
            "execution_authorized": False, "runtime_decision": runtime["decision"],
            "runtime_reason": runtime["reason"],
            "runtime_argument_proof": runtime.get("argument_proof", action_proof(event)),
            "host_binding_used": host_bound, "host_preflight": host_preview,
            "replacement": runtime.get("replacement"),
            "host_effect_reconciled": runtime.get("reconciled_synthetic_effect", False),
            "evidence_digest": runtime.get("evidence_digest"),
            "evidence_request": runtime.get("evidence_request"),
            "decision_trace": decision_trace(plan)}


def check(wire):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    return json.dumps(evaluate(json.loads(wire, object_pairs_hook=_unique)),
                      separators=(",", ":"), ensure_ascii=True)


def screen(wire: str) -> str:
    """Official standalone text outcome; never provides execution authority."""
    from evidenarc.text_screen import screen_wire
    return json.dumps(screen_wire(wire), separators=(",", ":"), ensure_ascii=True)


def create_session(init=None):
    """Official stateful entrypoint; strict runtime, not admission semantics."""
    from evidenarc.session_evidence import StrictSessionGuard
    return StrictSessionGuard(init)
