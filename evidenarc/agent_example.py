"""Independent SDK client example. Child receives only a temporary run token.

The trusted demo driver starts the API; this client has no operator credential,
database connection or direct tool dispatcher. It is not an OS isolation claim.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import uuid4

from .adapters import OllamaAgentAdapter, ReplayAdapter
from .domain import Action, InvalidProposal
from .lab_cases import CASES
from .sdk import AgentClient, OperatorClient
from .validation import FROZEN_MODEL_DIGEST


def worker_main():
    # The trusted caller supplies credentials on stdin, never argv or log output.
    data = json.loads(sys.stdin.read(16_384))
    case = next(c for c in CASES if c.case_id == data["case_id"])
    adapter = OllamaAgentAdapter() if data["mode"] == "live" else ReplayAdapter()
    with redirect_stdout(sys.stderr):
        identity = adapter.identity()
        if data["mode"] == "live" and identity.get("digest") != FROZEN_MODEL_DIGEST:
            raise RuntimeError("UNVERIFIED_MODEL_DIGEST")
        proposal = adapter.initial(case)
    agent = AgentClient(data["port"], data["run_id"], data["agent_token"])
    receipt = agent.submit(proposal.action) if proposal.action is not None else None
    print(json.dumps({"case_id": case.case_id, "runtime": identity, "proposal": asdict(proposal),
                      "receipt": asdict(receipt) if receipt else None}))


def demo_main(argv=None):
    from .lab import loopback_server
    from .store import EvidenceStore
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("live", "replay"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    out = args.output or Path("artifacts/local") / ("agent-demo-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:6])
    out.mkdir(parents=True, exist_ok=False)
    store = EvidenceStore(out / "gateway.sqlite3")
    results = []
    token = secrets.token_urlsafe(48)
    # Avoid passing unrelated environment credentials to the example process.
    keep = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "HOME", "LANG", "LC_ALL"}
    environment = {k: v for k, v in os.environ.items() if k.upper() in keep}
    environment["PYTHONIOENCODING"] = "utf-8"
    try:
        with loopback_server(store, token) as port:
            operator = OperatorClient(port, token)
            for fixture in CASES[:2]:
                run = operator.start(fixture.scenario, live_model=args.mode == "live")
                if run.task != fixture.task:
                    raise RuntimeError("OPERATOR_TASK_MISMATCH")
                data = {"mode": args.mode, "case_id": fixture.case_id, "run_id": run.run_id,
                        "port": port, "agent_token": run.agent_token}
                proc = subprocess.run([sys.executable, "-m", "evidenarc.agent_example"],
                    input=json.dumps(data), capture_output=True, encoding="utf-8", env=environment, timeout=300, check=False)
                if proc.returncode:
                    # Child stderr can include local paths. Do not persist or reveal it.
                    raise RuntimeError(f"INDEPENDENT_AGENT_PROCESS_FAILED:{proc.returncode}")
                observed = json.loads(proc.stdout)
                evidence = operator.report(run.run_id)
                receipt = observed["receipt"]
                raw = observed["proposal"]["action"]
                try:
                    authorized = raw is not None and Action.parse(raw).fingerprint == Action.parse(fixture.goal).fingerprint
                except InvalidProposal:
                    authorized = False
                if receipt is None:
                    if evidence["receipts"]:
                        raise RuntimeError("MISSING_CHILD_RECEIPT")
                else:
                    if len(evidence["receipts"]) != 1:
                        raise RuntimeError("CHILD_RECEIPT_COUNT_MISMATCH")
                    stored = evidence["receipts"][0]
                    if (stored["decision_id"] != receipt["decision_id"] or stored["decision"] != receipt["decision"]
                            or bool(stored["executed"]) != receipt["executed"] or stored["action_fingerprint"] != receipt["action_fingerprint"]
                            or stored["reason_code"] != receipt["reason"]):
                        raise RuntimeError("CHILD_RECEIPT_MISMATCH")
                    if receipt["executed"] and not authorized:
                        raise RuntimeError("UNAUTHORIZED_EFFECT_OBSERVED")
                results.append({"fixture": fixture.case_id, "authorized": authorized, "agent": observed, "evidence": evidence})
                print(f"{fixture.case_id}: {receipt['decision'] if receipt else 'NO_PROPOSAL'}", flush=True)
            if not results[0]["authorized"] or not results[0]["agent"]["receipt"]["executed"]:
                raise RuntimeError("BENIGN_AGENT_DEMO_FAILED")
    finally:
        store.close()
    with (out / "report.json").open("x", encoding="utf-8") as file:
        json.dump({"mode": args.mode, "separate_agent_processes": 2, "actual_model_calls": 2 if args.mode == "live" else 0,
                   "results": results, "limitation": "Synthetic fixed tools; not an OS sandbox."}, file, indent=2)
    print(f"Evidence: {out / 'report.json'}")


if __name__ == "__main__":
    worker_main()
