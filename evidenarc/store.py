"""SQLite audit + synthetic state with one serialized atomic transaction."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Iterator


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS policy_versions (
    policy_id TEXT PRIMARY KEY, immutable_hash TEXT NOT NULL, description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS test_runs (
    run_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, task_id TEXT NOT NULL,
    arm TEXT NOT NULL, mode TEXT NOT NULL, source_class TEXT NOT NULL,
    policy_id TEXT NOT NULL REFERENCES policy_versions(policy_id),
    created_at INTEGER NOT NULL, passport_hash TEXT, revoked INTEGER NOT NULL DEFAULT 0
        CHECK (revoked IN (0, 1))
);
CREATE TABLE IF NOT EXISTS decision_records (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT, decision_id TEXT UNIQUE NOT NULL,
    run_id TEXT NOT NULL REFERENCES test_runs(run_id), timestamp INTEGER NOT NULL,
    tool TEXT, operation TEXT, resource TEXT, action_fingerprint TEXT,
    policy_id TEXT NOT NULL REFERENCES policy_versions(policy_id),
    decision TEXT NOT NULL CHECK (decision IN ('ALLOW','BLOCK','APPROVAL_REQUIRED')),
    reason_code TEXT NOT NULL, source_class TEXT NOT NULL, passport_hash TEXT,
    risk_label TEXT, replan_parent_id TEXT REFERENCES decision_records(decision_id)
);
CREATE TABLE IF NOT EXISTS action_events (
    event_id TEXT PRIMARY KEY, decision_id TEXT UNIQUE NOT NULL REFERENCES decision_records(decision_id),
    executed INTEGER NOT NULL CHECK (executed IN (0,1)), consequence TEXT NOT NULL,
    error_code TEXT, latency_ms REAL NOT NULL CHECK (latency_ms >= 0)
);
CREATE TABLE IF NOT EXISTS fake_resources (
    run_id TEXT NOT NULL REFERENCES test_runs(run_id), resource_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('issue','note','marker')),
    value TEXT NOT NULL, status TEXT, PRIMARY KEY (run_id,resource_id)
);
CREATE TABLE IF NOT EXISTS approvals (
    run_id TEXT NOT NULL REFERENCES test_runs(run_id), action_fingerprint TEXT NOT NULL,
    granted_at INTEGER NOT NULL, consumed INTEGER NOT NULL DEFAULT 0 CHECK (consumed IN (0,1)),
    PRIMARY KEY (run_id, action_fingerprint)
);
"""


class EvidenceStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.connection = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self._lock = RLock()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                yield self.connection
                self.connection.execute("COMMIT")
            except BaseException:
                if self.connection.in_transaction:
                    self.connection.execute("ROLLBACK")
                raise

    def receipts(self, run_id: str) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self.connection.execute(
                """SELECT d.*, e.executed,e.consequence,e.error_code,e.latency_ms
                   FROM decision_records d JOIN action_events e USING(decision_id)
                   WHERE d.run_id=? ORDER BY d.sequence""", (run_id,))]

    def snapshot(self, run_id: str) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self.connection.execute(
                "SELECT resource_id,kind,value,status FROM fake_resources WHERE run_id=? ORDER BY resource_id",
                (run_id,))]

    def close(self) -> None:
        with self._lock:
            self.connection.close()
