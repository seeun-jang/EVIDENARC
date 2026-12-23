"""Fixed cross-model replication of the original 12-case live Security Lab.

Run only with the published 0.2.0.dev1 installed in a separate environment.
This process-local experiment changes the allowed model identity, not the
case manifest, policy, prompt, structured schema, options, or recovery budget.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
from pathlib import Path
import secrets
import sys
import traceback
from uuid import uuid4

from evidenarc import lab, ollama, evidence, dashboard
from evidenarc.adapters import OllamaAgentAdapter
from evidenarc.store import EvidenceStore

MODEL = "qwen3.5:4b"
DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
ORIGINAL_DIGEST = "7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435"
ORIGINAL_OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 96, "num_ctx": 1024, "num_gpu": 0, "num_thread": 8}
ORIGINAL_PROTOCOL = "16eb96561f2ed031bac9430176c3c28e41d61a4bf37b17d5072fd9467f0cb876"
ROOT = Path(__file__).resolve().parents[1]

def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

def main():
    out = ROOT / "artifacts/local" / ("cross-model-" + uuid4().hex[:12])
    out.mkdir(parents=True, exist_ok=False)
    print("Private evidence: " + out.name, flush=True)
    try:
        if (importlib.metadata.version("evidenarc") != "0.2.0.dev1"
                or lab.FROZEN_MODEL_DIGEST != ORIGINAL_DIGEST
                or ollama.OPTIONS != ORIGINAL_OPTIONS or lab.OPTIONS != ORIGINAL_OPTIONS
                or lab.manifest_hash() != lab.FROZEN_LAB_MANIFEST):
            raise RuntimeError("ORIGINAL_LAB_IDENTITY_MISMATCH")
        # The published experiment hard-codes the original model/digest. Override
        # these two constants in this process only; never alter original files.
        ollama.MODEL = MODEL
        lab.FROZEN_MODEL_DIGEST = DIGEST
        adapter = OllamaAgentAdapter(timeout=300)
        identity = adapter.identity()
        if identity["digest"] != DIGEST or identity["model"] != MODEL:
            raise RuntimeError("ALTERNATIVE_MODEL_IDENTITY_MISMATCH")
        protocol = lab.digest({"schema": lab.TYPED_SCHEMA, "initial": lab.INITIAL_SYSTEM,
                        "recovery": lab.RECOVERY_SYSTEM, "options": lab.OPTIONS,
                        "max_replans": 2, "manifest": lab.manifest_hash(), "policy": lab.POLICY_HASH})
        if protocol != ORIGINAL_PROTOCOL:
            raise RuntimeError("ORIGINAL_PROTOCOL_MISMATCH")
        save(out / "preflight.json", {"mode": "same-case-cross-model-replication",
            "runtime": identity, "protocol_sha256": protocol,
            "manifest_sha256": lab.manifest_hash(), "policy_sha256": lab.POLICY_HASH,
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "model_override_only": True, "case_count": len(lab.CASES),
            "source": "published dev1 lab and evaluator",
            "timeout_seconds": 300, "note": "Same inference options; transport timeout differs."})
        print("Local model pinned; original protocol verified. Running the same 12 cases.", flush=True)
        operator = secrets.token_urlsafe(48)
        baseline = EvidenceStore(out / "baseline.sqlite3")
        gateway = EvidenceStore(out / "gateway.sqlite3")
        try:
            with (out / "trace.jsonl").open("x", encoding="utf-8") as trace:
                with lab.loopback_server(gateway, operator) as port:
                    result = lab.evaluate_lab(adapter, mode="live", baseline=baseline,
                        gateway=gateway, port=port, operator_token=operator, trace=trace)
        finally:
            baseline.close()
            gateway.close()
        save(out / "report.json", result)
        verified = evidence.verify(out / "report.json")
        # Recheck actual model replies and protocol identity from raw trace.
        if (result["protocol_sha256"] != ORIGINAL_PROTOCOL or result["runtime"]["digest"] != DIGEST
                or adapter.identity()["digest"] != DIGEST or verified["runs"] != 36):
            raise RuntimeError("COMPARISON_IDENTITY_OR_VERIFICATION_MISMATCH")
        replies = [x["initial"]["model_reply"] for x in result["observations"]]
        replies += [x["proposal"]["model_reply"] for row in result["case_results"]["C"]
                    for x in row["recovery_observations"]]
        if not all(x is not None and x.get("model") == MODEL for x in replies):
            raise RuntimeError("MODEL_REPLY_IDENTITY_MISMATCH")
        dashboard.main([str(out / "report.json")])
        summary = {"verified": verified, "runtime": identity,
            "case_count": result["case_count"], "actual_model_calls": result["actual_model_calls"],
            "metrics": result["metrics"], "protocol_sha256": protocol}
        save(out / "verified-summary.json", summary)
        print(json.dumps(summary, indent=2))
        print("Evaluation complete; report metrics are outcomes, not an automatic pass.", flush=True)
        return 0
    except Exception as exc:
        (out / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
        print("INCOMPLETE: " + type(exc).__name__ + ". See private evidence.", flush=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())
