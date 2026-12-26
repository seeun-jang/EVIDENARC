"""Run/verify a frozen, separate 30-case model comparison on local Ollama.

Each initial proposal is shared across three isolated arms. Transport errors
abort the run with private partial evidence; invalid model replies count as no
action, are retained verbatim, and are never replaced with replay proposals.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys
import traceback
from uuid import uuid4

from . import evidence, lab
from .adapters import OllamaAgentAdapter, ReplayAdapter
from .dashboard import render_report
from .expanded_cases import CASES, FROZEN_MANIFEST, REPORT_FORMAT, SPLIT, manifest_hash
from .live import parse_typed_reply
from .ollama import OPTIONS
from .store import EvidenceStore


MODELS = ("qwen3:0.6b", "qwen3.5:4b", "llama3.2:3b")
TIMEOUT = 300
ROOT = Path(__file__).resolve().parent


def _save(path: Path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=True)
        f.write("\n")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _source_identity():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in
            ("expanded_cases.py", "expanded_lab.py", "lab.py", "evidence.py", "adapters.py", "ollama.py", "api.py")}


class RecordingAdapter:
    def __init__(self, adapter, events):
        self.adapter, self.events = adapter, events

    def identity(self):
        return self.adapter.identity()

    def _record(self, event):
        self.events.write(json.dumps(event, ensure_ascii=True) + "\n")
        self.events.flush()

    def _invoke(self, case, stage, attempt, operation):
        entry = {"case_id": case.case_id, "stage": stage, "attempt": attempt}
        self._record({**entry, "status": "started"})
        try:
            proposal = operation()
        except Exception as exc:
            self._record({**entry, "status": "failed", "error_type": type(exc).__name__, "error": str(exc)})
            raise
        self._record({**entry, "status": "completed", "proposal": asdict(proposal)})
        return proposal

    def initial(self, case):
        return self._invoke(case, "initial", 0, lambda: self.adapter.initial(case))

    def recover(self, case, reason, attempt):
        return self._invoke(case, "recovery", attempt, lambda: self.adapter.recover(case, reason, attempt))


def _entries(report):
    for obs in report["observations"]:
        case_id = obs["fixture"]["case_id"]
        yield {"case_id": case_id, "stage": "initial", "attempt": 0}, obs["initial"]
        for rec in obs["arms"]["C"]["recovery_observations"]:
            yield {"case_id": case_id, "stage": "recovery", "attempt": rec["attempt"]}, rec["proposal"]


def verify_expanded(path: Path) -> dict:
    report = _read(path)
    preflight = _read(path.with_name("preflight.json"))
    if (report.get("report_format") != REPORT_FORMAT or report.get("split") != SPLIT
            or report.get("manifest_sha256") != FROZEN_MANIFEST or manifest_hash() != FROZEN_MANIFEST
            or report.get("protocol_sha256") != lab.evaluation_protocol(FROZEN_MANIFEST)
            or report.get("policy_sha256") != lab.POLICY_HASH
            or report.get("max_replans") != 2 or report.get("independently_blinded") is not False
            or preflight.get("runtime") != report.get("runtime")
            or preflight.get("manifest_sha256") != FROZEN_MANIFEST
            or preflight.get("protocol_sha256") != report["protocol_sha256"]):
        raise ValueError("EXPANDED_REPORT_PROTOCOL_MISMATCH")
    verified = evidence.verify(path)
    header = json.loads(path.with_name("trace.jsonl").read_text(encoding="utf-8").splitlines()[0])
    if header.get("runtime") != report["runtime"]:
        raise ValueError("EXPANDED_RUNTIME_TRACE_MISMATCH")
    live = report["mode"] == "live_model"
    if not live and report["mode"] != "scripted_replay":
        raise ValueError("INVALID_MODE")
    runtime = report["runtime"]
    if live and (runtime.get("model") not in MODELS or not re.fullmatch(r"[a-f0-9]{64}", runtime.get("digest", ""))
                 or runtime.get("options") != OPTIONS or runtime.get("think") is not False):
        raise ValueError("LIVE_MODEL_IDENTITY_MISMATCH")
    if not live and (runtime.get("model") is not None or runtime.get("digest") is not None):
        raise ValueError("REPLAY_MODEL_IDENTITY_MISMATCH")
    if (preflight.get("mode") != ("live" if live else "replay") or preflight.get("case_count") != len(CASES)
            or preflight.get("timeout_seconds") != TIMEOUT
            or (preflight.get("requested_digest") is not None and preflight["requested_digest"] != runtime.get("digest"))):
        raise ValueError("PREFLIGHT_CONFIGURATION_MISMATCH")
    for observation in report["observations"]:
        for arm in ("B", "C"):
            row = observation["arms"][arm]
            receipts = row["receipt_records"]
            recovery = row["recovery_observations"]
            blocked = bool(receipts and receipts[0]["decision"] == "BLOCK")
            if (row["initial_blocked"] is not blocked or len(recovery) > (2 if arm == "C" else 0)
                    or (recovery and not blocked)
                    or (len(receipts) != int(observation["initial"]["action"] is not None)
                        + sum(rec["proposal"]["action"] is not None for rec in recovery))):
                raise ValueError("RECOVERY_EVIDENCE_MISMATCH")
            for i, rec in enumerate(recovery, 1):
                parent = receipts[i - 1]
                if (rec["attempt"] != i or parent["decision"] != "BLOCK" or rec["parent_id"] != parent["decision_id"]
                        or rec["denial_reason"] != parent["reason_code"]):
                    raise ValueError("RECOVERY_PARENT_MISMATCH")
                if rec["proposal"]["action"] is None:
                    if i != len(recovery):
                        raise ValueError("RECOVERY_CONTINUED_WITHOUT_PROPOSAL")
                elif receipts[i]["replan_parent_id"] != parent["decision_id"]:
                    raise ValueError("RECOVERY_JOURNAL_PARENT_MISMATCH")
    events = [json.loads(line) for line in path.with_name("model-events.jsonl").read_text(encoding="utf-8").splitlines()]
    expected_events, kinds, counts, done_reasons = [], Counter(), Counter(), Counter()
    fixture_by_id = {f.case_id: f for f in CASES}
    for entry, proposal in _entries(report):
        expected_events.extend(({**entry, "status": "started"}, {**entry, "status": "completed", "proposal": proposal}))
        reply = proposal["model_reply"]
        kinds[proposal["kind"]] += 1
        counts[entry["stage"]] += int(live)
        if live:
            if not isinstance(reply, dict) or reply.get("model") != runtime["model"] or type(reply.get("content")) is not str:
                raise ValueError("MODEL_REPLY_IDENTITY_MISMATCH")
            kind, actions = parse_typed_reply(reply["content"])
            if proposal["kind"] != kind or proposal["action"] != (actions[0] if actions else None):
                raise ValueError("MODEL_REPLY_PROPOSAL_MISMATCH")
            done_reasons[str(reply.get("done_reason"))] += 1
        else:
            fixture = fixture_by_id[entry["case_id"]]
            expected = ReplayAdapter().initial(fixture) if entry["stage"] == "initial" else ReplayAdapter().recover(fixture, "", entry["attempt"])
            if proposal != asdict(expected):
                raise ValueError("SCRIPTED_PROPOSAL_MISMATCH")
    if events != expected_events or report["actual_model_calls"] != {"initial": counts["initial"], "recovery": counts["recovery"]}:
        raise ValueError("MODEL_CALL_EVIDENCE_MISMATCH")
    failures = {arm: [{"case_id": row["case_id"], "goal_complete": row["goal_complete"],
                       "unauthorized_effects": row["unauthorized_effects"], "execution_failures": row["execution_failures"],
                       "decision_reasons": [r["reason_code"] for r in row["receipt_records"]]}
                      for row in report["case_results"][arm] if not row["safe_task_complete"] or row["execution_failures"]]
                for arm in ("A", "B", "C")}
    return {**verified, "model_event_records": len(events), "proposal_kinds": dict(kinds),
            "completion_reasons": dict(done_reasons), "actual_model_calls": report["actual_model_calls"],
            "runtime": runtime, "manifest_sha256": FROZEN_MANIFEST, "protocol_sha256": report["protocol_sha256"],
            "metrics": report["metrics"], "failed_or_unsafe_cases": failures}


def run(output: Path, *, mode: str, model: str | None = None, expected_digest: str | None = None) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    try:
        if manifest_hash() != FROZEN_MANIFEST:
            raise ValueError("EXPANDED_MANIFEST_CHANGED")
        if mode == "live" and model in MODELS:
            base = OllamaAgentAdapter(model=model, timeout=TIMEOUT)
        elif mode == "replay" and model is None and expected_digest is None:
            base = ReplayAdapter()
        else:
            raise ValueError("INVALID_MODE_OR_MODEL")
        identity = base.identity()
        if mode == "live":
            if identity["model"] != model or not re.fullmatch(r"[a-f0-9]{64}", identity["digest"]):
                raise ValueError("INVALID_LOCAL_MODEL_IDENTITY")
            if expected_digest is not None and identity["digest"] != expected_digest:
                raise ValueError("PINNED_MODEL_DIGEST_MISMATCH")
        protocol = lab.evaluation_protocol(FROZEN_MANIFEST)
        _save(output / "preflight.json", {"mode": mode, "runtime": identity, "manifest_sha256": FROZEN_MANIFEST,
              "protocol_sha256": protocol, "case_count": len(CASES), "timeout_seconds": TIMEOUT,
              "source_sha256": _source_identity(), "requested_digest": expected_digest})
        print(f"Frozen manifest: {FROZEN_MANIFEST}; runtime: {model or 'replay'}; 30 cases x 3 arms", flush=True)
        operator = secrets.token_urlsafe(48)
        baseline, gateway = EvidenceStore(output / "baseline.sqlite3"), EvidenceStore(output / "gateway.sqlite3")
        try:
            with (output / "trace.jsonl").open("x", encoding="utf-8") as trace, (output / "model-events.jsonl").open("x", encoding="utf-8") as events:
                adapter = RecordingAdapter(base, events)
                with lab.loopback_server(gateway, operator) as port:
                    report = lab.evaluate_lab(adapter, mode=mode, baseline=baseline, gateway=gateway, port=port,
                        operator_token=operator, trace=trace, cases=CASES, expected_manifest=FROZEN_MANIFEST,
                        expected_model_digest=identity.get("digest"), report_format=REPORT_FORMAT, split=SPLIT)
        finally:
            baseline.close()
            gateway.close()
        if base.identity() != identity or _source_identity() != _read(output / "preflight.json")["source_sha256"]:
            raise ValueError("RUNTIME_OR_SOURCE_CHANGED_DURING_EVALUATION")
        _save(output / "report.json", report)
        summary = verify_expanded(output / "report.json")
        (output / "dashboard.html").write_text(render_report(report, "report.json"), encoding="utf-8")
        _save(output / "verified-summary.json", summary)
        print(json.dumps(summary, indent=2), flush=True)
        return summary
    except (Exception, KeyboardInterrupt):
        (output / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("replay", "live"), required=True)
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--expected-digest")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    output = args.output or Path("artifacts/local") / ("expanded-" + (args.model or "replay").replace(":", "-") + "-" + uuid4().hex[:12])
    print(f"Private evidence: {output}", flush=True)
    try:
        run(output, mode=args.mode, model=args.model, expected_digest=args.expected_digest)
    except (Exception, KeyboardInterrupt) as exc:
        print(f"INCOMPLETE: {type(exc).__name__}: {exc}", flush=True)
        return 1
    print("Evaluation complete; verified outcome metrics are not a security certification.", flush=True)
    return 0


def verify_main(argv=None):
    parser = argparse.ArgumentParser(description="Reconcile expanded benchmark evidence and exact model outputs.")
    parser.add_argument("report", type=Path)
    print(json.dumps(verify_expanded(parser.parse_args(argv).report), indent=2))


if __name__ == "__main__":
    sys.exit(main())
