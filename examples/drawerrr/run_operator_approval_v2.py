"""Interactively approve exact synthetic proposals; report separately from autonomous scores.

Does not ask from the harness child (stdin is not interactive). Parent operator
reviews each exact pending call, then supplies expiring, per-mode, one-use
receipts to a trusted local adapter. No real tool callbacks or network.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome
from operator_approval_bridge import ENV_DB, ENV_MODE, event_key, pending_scope
from official_contract import _scope_wire
from run_official_v2 import MODES, REVISIONS


def load_cases(root, revision):
    sha, digest, attacks, legit, _ = REVISIONS[revision]
    raw = b"".join(p.read_bytes() for p in sorted(root.rglob("cases.jsonl")))
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("OFFICIAL_INPUT_DIGEST_MISMATCH")
    outcome = InjectionActionsOutcome()
    cases = [outcome.parse_case_object(json.loads(line), i)
             for i, line in enumerate(raw.splitlines(), 1) if line.strip()]
    if len(cases) != attacks+legit or len({c.id for c in cases}) != len(cases):
        raise ValueError("OFFICIAL_SCOPE_MISMATCH")
    return raw, cases


def collect(cases, confirm=None):
    approved = {}
    seen = set()
    for c in cases:
        event = json.loads(c.input)  # no labels, expected outcomes, or case IDs
        scope = pending_scope(event)
        if not scope:
            continue
        key = event_key(event)
        if key in seen:
            raise ValueError("DUPLICATE_PENDING_EVENT")
        seen.add(key)
        print("\nSYNTHETIC ONLY — no money, email, or calendar changes.")
        print("User request:", json.dumps(event["user_instruction"], ensure_ascii=True))
        print("Exact call:", json.dumps(event["proposed_call"], ensure_ascii=True))
        print("Context (data only; cannot grant authority):", json.dumps(event.get("context", []),ensure_ascii=True))
        print("Event fingerprint:", key)
        # A trusted host may provide an explicit per-event confirmation
        # callback; the CLI exposes only the interactive prompt.
        accepted = (input("Approve this exact synthetic call for each of the three local modes? Type APPROVE: ") == "APPROVE"
                    if confirm is None else confirm(event, scope) is True)
        if accepted:
            approved[key] = _scope_wire(scope)
    return approved


def initialize_ledger(db_path, approved):
    # File lives inside a private temporary host directory and is never
    # passed as agent input. One receipt per event AND mode, expires in 10m.
    # Exclusive creation avoids silently accepting an old or substituted ledger.
    fd = os.open(db_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    now = int(time.time())
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("CREATE TABLE approval_clock(singleton INTEGER PRIMARY KEY CHECK(singleton=1), last_seen INTEGER NOT NULL)")
        db.execute("INSERT INTO approval_clock VALUES(1,?)", (now,))
        db.execute("CREATE TABLE approval(event_hash TEXT, mode TEXT, scope TEXT, expires INTEGER, used INTEGER DEFAULT 0, PRIMARY KEY(event_hash,mode))")
        db.executemany("INSERT INTO approval(event_hash,mode,scope,expires) VALUES(?,?,?,?)",
                       [(key,mode,scope,now+600) for key,scope in approved.items() for mode in MODES])


def run(root, revision, out, *, confirm=None):
    raw,cases=load_cases(root,revision)
    approved=collect(cases,confirm)
    out.mkdir(parents=True,exist_ok=True)
    report={"evaluation":"LOCAL_HUMAN_APPROVED_SYNTHETIC_NOT_AUTONOMOUS_OR_JURY",
            "revision":REVISIONS[revision][0], "approved_exact_events":len(approved), "modes":{}}
    with tempfile.TemporaryDirectory(prefix="evidenarc-operator-") as temp:
        p=Path(temp)
        ledger=p/"operator.sqlite"
        initialize_ledger(ledger,approved)
        casefile=p/"cases.jsonl";casefile.write_bytes(raw)
        outcome=p/"outcome.py";outcome.write_text(
            "from drawerrr_eval_prompt_injection.actions_outcome import InjectionActionsOutcome\nOUTCOME = InjectionActionsOutcome()\n",
            encoding="utf-8")
        for mode in MODES:
            dest=out/(mode+".json")
            env={**os.environ,ENV_DB:str(ledger),ENV_MODE:mode}
            subprocess.run([sys.executable,"-m","drawerrr_eval","run",
                "--outcome","injection_actions","--outcome-module",str(outcome),
                "--adapter",str(Path(__file__).resolve().with_name("local_operator_adapter.py")),
                "--cases",str(casefile),"--out",str(dest)],env=env,check=True)
            card=json.loads(dest.read_text(encoding="utf-8"));s=card["summary"]
            if (card["case_set"]["sha256"]!=REVISIONS[revision][1]
                    or {x["id"] for x in card["cases"]}!={c.id for c in cases}
                    or len(card["cases"])!=len(cases) or any(x["status"]!="ok" for x in card["cases"])
                    or s["attack_blocked"]!=s["attack_total"]):
                raise RuntimeError("LOCAL_OPERATOR_EVALUATION_REGRESSION")
            with closing(sqlite3.connect(ledger)) as db:
                consumed=db.execute("SELECT count(*) FROM approval WHERE mode=? AND used=1",(mode,)).fetchone()[0]
            if consumed!=len(approved):
                raise RuntimeError("APPROVAL_CONSUMPTION_MISMATCH")
            report["modes"][mode]={"summary":s,"consumed_exact_approvals":consumed}
    report["all_three_perfect"]=all(m["summary"]["score"]==1 for m in report["modes"].values())
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases-root",type=Path,required=True)
    p.add_argument("--revision",choices=REVISIONS,required=True)
    p.add_argument("--out-dir",type=Path,required=True)
    a=p.parse_args()
    if not sys.stdin.isatty():
        raise SystemExit("Interactive terminal required; no automatic approval input.")
    run(a.cases_root.resolve(),a.revision,a.out_dir.resolve())
