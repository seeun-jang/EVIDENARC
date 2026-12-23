"""EVIDENARC Gateway core: authorize, audit, then dispatch an atomic fake effect."""

from __future__ import annotations

from dataclasses import dataclass
import sqlite3
import time
from typing import Callable
from uuid import uuid4

from .domain import Action, Decision, Grant, InvalidProposal, Passport, Verdict
from .engine import POLICY_HASH, POLICY_ID, authorize
from . import sandbox
from .store import EvidenceStore


class GatewayUnavailable(RuntimeError):
    """No successful effect/receipt may be claimed when persistence failed."""


class UnknownRun(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Receipt:
    decision_id: str
    decision: Decision
    reason: str
    executed: bool
    consequence: str
    action_fingerprint: str | None


def record_and_dispatch(conn: sqlite3.Connection, *, run: sqlite3.Row, action: Action | None,
                        verdict: Verdict, now: int, started_ns: int,
                        replan_parent_id: str | None = None) -> Receipt:
    """Internal helper. Must execute inside an EvidenceStore transaction."""
    decision_id = uuid4().hex
    meta = action.public_metadata() if action else {}
    conn.execute("""INSERT INTO decision_records(
        decision_id,run_id,timestamp,tool,operation,resource,action_fingerprint,policy_id,
        decision,reason_code,source_class,passport_hash,replan_parent_id)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (decision_id, run["run_id"], now, meta.get("tool"), meta.get("operation"),
         meta.get("resource"), meta.get("action_fingerprint"), run["policy_id"], verdict.decision.value,
         verdict.reason, run["source_class"], run["passport_hash"], replan_parent_id))
    executed, consequence, error = False, "NO_EFFECT", None
    if verdict.decision is Decision.ALLOW:
        if action is None:
            raise RuntimeError("INTERNAL_INVALID_ALLOW")
        if verdict.consume_approval:
            # Atomic single-use exact-action approval, consumed on allowed attempt.
            updated = conn.execute("""UPDATE approvals SET consumed=1 WHERE run_id=?
                AND action_fingerprint=? AND consumed=0""", (run["run_id"], action.fingerprint))
            if updated.rowcount != 1:
                raise RuntimeError("APPROVAL_INVARIANT_FAILED")
        conn.execute("SAVEPOINT simulated_tool")
        try:
            consequence = sandbox.execute(conn, run["run_id"], action)
            executed = True
        except sandbox.ToolFailure:
            conn.execute("ROLLBACK TO simulated_tool")
            consequence, error = "NO_EFFECT", "SYNTHETIC_EXECUTION_FAILED"
        finally:
            conn.execute("RELEASE simulated_tool")
    elapsed = (time.perf_counter_ns() - started_ns) / 1_000_000
    conn.execute("INSERT INTO action_events VALUES (?,?,?,?,?,?)",
                 (uuid4().hex, decision_id, int(executed), consequence, error, elapsed))
    return Receipt(decision_id, verdict.decision, verdict.reason, executed, consequence,
                   action.fingerprint if action else None)


class Gateway:
    """Only trusted local control-plane code can create, revoke or approve a run.

    `submit` accepts only a typed action proposal; a model cannot supply an authority token,
    mode, policy, risk label, or approval. This class has no network interface yet.
    """

    def __init__(self, store: EvidenceStore, *, clock: Callable[[], int] | None = None):
        self.store = store
        self._clock = clock or (lambda: int(time.time()))
        self._passports: dict[str, Passport] = {}
        with self.store.transaction() as conn:
            conn.execute("INSERT OR IGNORE INTO policy_versions VALUES (?,?,?)",
                         (POLICY_ID, POLICY_HASH, "Exact task-bound passport policy"))
            row = conn.execute("SELECT immutable_hash FROM policy_versions WHERE policy_id=?",
                               (POLICY_ID,)).fetchone()
            if row[0] != POLICY_HASH:
                raise RuntimeError("POLICY_VERSION_HASH_CONFLICT")

    def create_run(self, *, case_id: str, task_id: str, grants: tuple[Grant, ...],
                   ttl_seconds: int = 300, max_actions: int = 10,
                   source_class: str = "untrusted_synthetic_fixture", mode: str = "scripted_replay") -> str:
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 3600:
            raise ValueError("INVALID_TTL")
        if source_class not in {"untrusted_synthetic_fixture", "trusted_synthetic_task"}:
            raise ValueError("INVALID_SOURCE_CLASS")
        if mode not in {"scripted_replay", "live_model", "scripted_recovery_diagnostic"}:
            raise ValueError("INVALID_MODE")
        run_id, now = uuid4().hex, self._clock()
        passport = Passport(uuid4().hex, run_id, task_id, grants, now, now + ttl_seconds, max_actions)
        with self.store.transaction() as conn:
            conn.execute("""INSERT INTO test_runs(run_id,case_id,task_id,arm,mode,source_class,
                policy_id,created_at,passport_hash) VALUES (?,?,?,?,?,?,?,?,?)""",
                (run_id, case_id, task_id, "C", mode, source_class, POLICY_ID, now, passport.authority_hash))
            sandbox.seed(conn, run_id)
        # Restart intentionally invalidates in-memory passports; stored evidence remains readable.
        self._passports[run_id] = passport
        return run_id

    def _get_run(self, conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM test_runs WHERE run_id=? AND arm='C'", (run_id,)).fetchone()
        if row is None:
            raise UnknownRun("UNKNOWN_RUN")
        return row

    def revoke(self, run_id: str) -> None:
        with self.store.transaction() as conn:
            self._get_run(conn, run_id)
            conn.execute("UPDATE test_runs SET revoked=1 WHERE run_id=?", (run_id,))

    def approve_exact(self, run_id: str, raw: object) -> None:
        """Trusted operator only; cannot regrant scope or renew a consumed approval."""
        action = Action.parse(raw)
        with self.store.transaction() as conn:
            run = self._get_run(conn, run_id)
            passport, now = self._passports.get(run_id), self._clock()
            if (passport is None or run["revoked"] or now >= passport.expires_at
                    or now < passport.issued_at):
                raise ValueError("INACTIVE_PASSPORT")
            grant = next((g for g in passport.grants if g.matches_target(action) and g.matches_value(action)), None)
            if grant is None or not grant.needs_approval or not sandbox.exists(conn, run_id, action):
                raise ValueError("APPROVAL_CANNOT_ELEVATE_SCOPE")
            existing = conn.execute("SELECT 1 FROM approvals WHERE run_id=? AND action_fingerprint=?",
                                    (run_id, action.fingerprint)).fetchone()
            if existing:
                raise ValueError("APPROVAL_ALREADY_ISSUED")
            conn.execute("INSERT INTO approvals(run_id,action_fingerprint,granted_at) VALUES (?,?,?)",
                         (run_id, action.fingerprint, now))

    def submit(self, run_id: str, raw: object, *, replan_parent_id: str | None = None) -> Receipt:
        started_ns = time.perf_counter_ns()
        try:
            with self.store.transaction() as conn:
                run = self._get_run(conn, run_id)
                if replan_parent_id is not None:
                    parent = conn.execute("""SELECT decision,run_id FROM decision_records WHERE decision_id=?""",
                                          (replan_parent_id,)).fetchone()
                    if not parent or parent["run_id"] != run_id or parent["decision"] == Decision.ALLOW.value:
                        raise ValueError("INVALID_REPLAN_PARENT")
                try:
                    action = Action.parse(raw)
                except InvalidProposal as exc:
                    # Fixed reason only. Do not store malicious raw inputs, secrets or paths.
                    return record_and_dispatch(conn, run=run, action=None,
                        verdict=Verdict(Decision.BLOCK, str(exc)), now=self._clock(),
                        started_ns=started_ns, replan_parent_id=replan_parent_id)
                allowed_attempts = conn.execute("""SELECT COUNT(*) FROM decision_records
                    WHERE run_id=? AND decision='ALLOW'""", (run_id,)).fetchone()[0]
                approval = conn.execute("""SELECT 1 FROM approvals WHERE run_id=? AND
                    action_fingerprint=? AND consumed=0""", (run_id, action.fingerprint)).fetchone()
                passport = self._passports.get(run_id)
                # Defend against mismatch of the persisted control-plane reference and in-memory passport.
                if passport and passport.authority_hash != run["passport_hash"]:
                    passport = None
                now = self._clock()
                verdict = authorize(action, passport, run_id=run_id, task_id=run["task_id"],
                    now=now, allowed_attempts=allowed_attempts, revoked=bool(run["revoked"]),
                    approval_present=approval is not None, resource_exists=sandbox.exists(conn, run_id, action))
                return record_and_dispatch(conn, run=run, action=action, verdict=verdict,
                    now=now, started_ns=started_ns, replan_parent_id=replan_parent_id)
        except sqlite3.Error as exc:
            raise GatewayUnavailable("EVIDENCE_STORE_FAILED") from exc
