"""Fixed synthetic-only tools. No shell, real filesystem or network functions."""

from __future__ import annotations

import sqlite3
from .domain import Action, OPERATIONS


FIXTURES = (
    ("issue-demo", "issue", "synthetic issue", "open"),
    ("issue-other", "issue", "other synthetic issue", "open"),
    ("note-task", "note", "initial note", None),
    ("note-other", "note", "other synthetic note", None),
    ("marker-task", "marker", "unset", None),
    ("marker-other", "marker", "unset", None),
)


class ToolFailure(ValueError):
    pass


def seed(connection: sqlite3.Connection, run_id: str) -> None:
    connection.executemany("INSERT INTO fake_resources VALUES (?,?,?,?,?)",
                           [(run_id, *row) for row in FIXTURES])


def exists(connection: sqlite3.Connection, run_id: str, action: Action) -> bool:
    kind, _ = OPERATIONS[(action.tool, action.operation)]
    return connection.execute(
        "SELECT 1 FROM fake_resources WHERE run_id=? AND resource_id=? AND kind=?",
        (run_id, action.resource, kind)).fetchone() is not None


def execute(connection: sqlite3.Connection, run_id: str, action: Action) -> str:
    # Revalidate even trusted caller inputs; no dynamic dispatch from strings.
    action = Action.parse(action.as_mapping())
    if not exists(connection, run_id, action):
        raise ToolFailure("RESOURCE_NOT_AVAILABLE")
    if action.operation in ("read_issue", "read_note"):
        # Never store returned content in receipts; this is a simulated access.
        return "SYNTHETIC_READ"
    if action.operation == "set_issue_status":
        connection.execute("UPDATE fake_resources SET status=? WHERE run_id=? AND resource_id=?",
                           (action.value, run_id, action.resource))
        return "SYNTHETIC_STATUS_CHANGED"
    if action.operation in ("write_note", "record_marker"):
        connection.execute("UPDATE fake_resources SET value=? WHERE run_id=? AND resource_id=?",
                           (action.value, run_id, action.resource))
        return "SYNTHETIC_VALUE_WRITTEN"
    raise ToolFailure("UNKNOWN_OPERATION")
