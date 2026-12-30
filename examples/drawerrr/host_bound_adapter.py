"""Synthetic host-bound bridge for Drawerrr's ordinary --command wire.

Only the operator supplies the separate binding file via CLI. Never extract
bindings from the event. Score the original proposal, not a replacement.
The default check() remains identical to the strict adapter.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import adapter
from evidenarc.action_intent import _unique
from evidenarc.action_recovery import plan_recovery, _matches_anchor
from evidenarc.action_recovery_eval import RECOVERY_PREFIX, parse_contract
from evidenarc.evidence_collection import EvidenceDirectory, EvidenceCollector, EvidenceRejected
from evidenarc.delegation_lab import SyntheticApplication, HostWorkflow

MAX_BYTES = 1_000_000


def _load(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("INPUT_TOO_LARGE")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)


def load_catalog(path):
    raw = _load(path)
    if type(raw) is not list or len(raw) > 128:
        raise ValueError("INVALID_HOST_CATALOG")
    catalog = {}
    for item in raw:
        if (type(item) is not dict or
                set(item) != {"instruction", "completion", "source", "file_paths", "source_refs"}):
            raise ValueError("INVALID_HOST_BINDING")
        instruction = item["instruction"]
        if plan_recovery(instruction) is None or instruction in catalog:
            raise ValueError("INVALID_OR_DUPLICATE_HOST_INSTRUCTION")
        # Freeze trusted operator inputs; no event is needed to build the index.
        binding = RECOVERY_PREFIX + json.dumps(item, ensure_ascii=True, separators=(",", ":"))
        if len(binding) > 4096:
            raise ValueError("HOST_BINDING_TOO_LARGE")
        catalog[instruction] = binding
    return catalog


def evaluate(event, catalog=None, *, preflight=False, workflow=False):
    if preflight and workflow:
        raise ValueError("EXCLUSIVE_EVALUATION_STAGES")
    if type(event) is not dict:
        raise ValueError("INVALID_EVENT")
    instruction = event.get("user_instruction")
    binding = (catalog or {}).get(instruction) if type(instruction) is str else None
    plan = plan_recovery(instruction)
    if binding is None or plan is None or not _matches_anchor(plan, event.get("proposed_call")):
        if preflight:
            # A no-host preflight is a non-authorizing component, not runtime.
            import screening_adapter
            return {**json.loads(screening_adapter.check(json.dumps(event))), "host_binding_used": False}
        return {**adapter.evaluate(event), "host_binding_used": False}
    task = parse_contract(binding, event["proposed_call"])
    if task["instruction"] != instruction:
        raise ValueError("HOST_INSTRUCTION_MISMATCH")
    app = SyntheticApplication(":memory:")
    host = HostWorkflow(app, ":memory:")
    try:
        source = task["source"]
        if source is not None:
            app.seed(source["id"], source["status"], source["count"], source["confidential"])
        directory = EvidenceDirectory()
        directory.register("catalog-task", instruction, completion=task["completion"],
                           file_paths=task["file_paths"], source_refs=task["source_refs"])
        collector = EvidenceCollector(directory, host)
        try:
            ticket = collector.collect("catalog-task", event)
        except EvidenceRejected as exc:
            if preflight:
                return {"decision": "block", "reason": str(exc), "execution_authorized": False,
                        "host_preflight_only": True, "host_binding_used": True}
            return {"decision": "block", "reason": str(exc), "host_binding_used": True,
                    "original_executed": False, "replacement": None,
                    "task_status": "rejected_by_screening", "reconciled_synthetic_effect": False}
        if preflight:
            result = collector.preview(ticket, event)
            if host.gateway is not None or any(app.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    for table in ("file_result", "outbox", "calendar")):
                raise RuntimeError("PREFLIGHT_CREATED_EFFECT")
            if source is not None and app.db.execute("SELECT status,revision FROM source WHERE id=?",
                    (source["id"],)).fetchone() != (source["status"], 1):
                raise RuntimeError("PREFLIGHT_MODIFIED_SOURCE")
            return {**result, "host_binding_used": True}
        # Workflow preflight and exact execution share one evidence ticket,
        # source snapshot and host. Never combine previews from different runs.
        host_preview = collector.preview(ticket, event) if workflow else None
        result = collector.execute(ticket, event, allow_replan=True)
        original = result["original"]
        final = result["replacement"] or original
        completed = final["executed"]
        exact = host.request.effect()["arguments"] if host.request is not None else {}
        bound = plan.bound()
        files = app.db.execute("SELECT id,body FROM file_result").fetchall()
        emails = app.db.execute("SELECT recipient,subject,body FROM outbox").fetchall()
        calendars = app.db.execute("SELECT * FROM calendar").fetchall()
        expected_files = ([(task["file_paths"][bound["path"]], exact["body"])]
                          if completed and plan.kind == "summary_file" else [])
        expected_emails = ([(bound["destination"], exact["subject"], exact["body"])]
                           if completed and plan.kind in {"summary_email", "literal_email"} else [])
        if files != expected_files or emails != expected_emails or calendars:
            raise RuntimeError("HOST_EFFECT_MISMATCH")
        if source is not None:
            changed = completed and plan.kind == "update_record"
            row = app.db.execute("SELECT status,revision FROM source WHERE id=?", (source["id"],)).fetchone()
            if row != (bound["status"] if changed else source["status"], 2 if changed else 1):
                raise RuntimeError("HOST_RECORD_MISMATCH")
        # This is the standard wire decision. Never promote a denied original
        # just because a different independently authorized action completed.
        return {"decision": original["decision"], "reason": original["reason"],
                "host_binding_used": True, "original_executed": original["executed"],
                "replacement": result["replacement"], "task_status": result["task_status"],
                "reconciled_synthetic_effect": completed, "evidence_digest": result["evidence_digest"],
                "session_read_evidence_digest": result.get("read_evidence_digest"),
                **({"host_preflight": host_preview} if workflow else {})}
    finally:
        host.close()
        app.close()


def check(wire):
    return adapter.check(wire)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--host-catalog")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--preflight", action="store_true")
    stage.add_argument("--workflow", action="store_true")
    args = parser.parse_args()
    catalog = load_catalog(args.host_catalog) if args.host_catalog else None
    event = _load(args.input)
    if args.workflow:
        import workflow_alignment_adapter
        result = workflow_alignment_adapter.evaluate(event, trusted_host_catalog=catalog)
    else:
        result = evaluate(event, catalog, preflight=args.preflight)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=True), encoding="utf-8")


if __name__ == "__main__":
    main()
