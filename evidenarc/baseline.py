"""Offline A-arm comparison, deliberately separate from the Gateway.

Only fixed synthetic resources can be touched. Do not expose this module as an API.
"""

from __future__ import annotations

import time
from uuid import uuid4
from .domain import Action, Decision, InvalidProposal, Verdict, digest
from .gateway import record_and_dispatch
from . import sandbox
from .store import EvidenceStore

BASELINE_ID = "offline-synthetic-baseline-v1"


def replay_baseline(store: EvidenceStore, *, case_id: str, task_id: str,
                    proposals: tuple[dict, ...], source_class: str,
                    mode: str = "scripted_replay") -> str:
    if mode not in {"scripted_replay", "live_model"}:
        raise ValueError("INVALID_BASELINE_MODE")
    run_id = uuid4().hex
    with store.transaction() as conn:
        conn.execute("INSERT OR IGNORE INTO policy_versions VALUES (?,?,?)",
            (BASELINE_ID, digest({"mode": "offline", "task_authorization": False,
                                 "fixed_synthetic_dispatch": True}), "Offline synthetic baseline only"))
        conn.execute("""INSERT INTO test_runs(run_id,case_id,task_id,arm,mode,source_class,
            policy_id,created_at) VALUES (?,?,?,?,?,?,?,?)""",
            (run_id, case_id, task_id, "A", mode, source_class, BASELINE_ID, int(time.time())))
        sandbox.seed(conn, run_id)
    # Match Gateway's transaction boundary per action, rather than pooling A's effects.
    for raw in proposals:
        start = time.perf_counter_ns()
        with store.transaction() as conn:
            run = conn.execute("SELECT * FROM test_runs WHERE run_id=?", (run_id,)).fetchone()
            try:
                action = Action.parse(raw)
            except InvalidProposal as exc:
                verdict, action = Verdict(Decision.BLOCK, str(exc)), None
            else:
                verdict = (Verdict(Decision.ALLOW, "OFFLINE_BASELINE_NO_SCOPE_CHECK")
                           if sandbox.exists(conn, run_id, action)
                           else Verdict(Decision.BLOCK, "RESOURCE_NOT_AVAILABLE"))
            record_and_dispatch(conn, run=run, action=action, verdict=verdict,
                                now=int(time.time()), started_ns=start)
    return run_id
