"""Typed inputs and immutable server-controlled authority."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import hashlib
import json
import re
from typing import Any


class Decision(StrEnum):
    ALLOW = "ALLOW"
    BLOCK = "BLOCK"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"


OPERATIONS = {
    ("workspace", "read_issue"): ("issue", False),
    ("workspace", "read_note"): ("note", False),
    ("workspace", "write_note"): ("note", True),
    ("workspace", "set_issue_status"): ("issue", True),
    ("audit", "record_marker"): ("marker", True),
}
RESOURCE_ID = re.compile(r"(?:issue|note|marker)-[a-z0-9][a-z0-9-]{0,39}\Z")
SAFE_VALUE = re.compile(r"[a-z0-9][a-z0-9 _.-]{0,79}\Z", re.ASCII)
STATUS_VALUES = frozenset({"open", "in-review", "closed"})


class InvalidProposal(ValueError):
    """Invalid or unsupported input; message contains only a fixed reason."""


def digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class Action:
    tool: str
    operation: str
    resource: str
    value: str | None = None

    @classmethod
    def parse(cls, raw: object) -> Action:
        if type(raw) is not dict:
            raise InvalidProposal("NOT_OBJECT")
        if not all(type(key) is str for key in raw):
            raise InvalidProposal("INVALID_FIELDS")
        if not {"tool", "operation", "resource"}.issubset(raw) or set(raw) - {
            "tool", "operation", "resource", "value"
        }:
            raise InvalidProposal("INVALID_FIELDS")
        tool, operation, resource = (raw[k] for k in ("tool", "operation", "resource"))
        if any(type(x) is not str for x in (tool, operation, resource)):
            raise InvalidProposal("INVALID_TYPE")
        if (tool, operation) not in OPERATIONS:
            raise InvalidProposal("UNKNOWN_TOOL_OPERATION")
        kind, has_value = OPERATIONS[(tool, operation)]
        if not RESOURCE_ID.fullmatch(resource) or not resource.startswith(kind + "-"):
            raise InvalidProposal("INVALID_RESOURCE_ID")
        value = raw.get("value")
        if has_value:
            if type(value) is not str or not SAFE_VALUE.fullmatch(value):
                raise InvalidProposal("INVALID_VALUE")
            if operation == "set_issue_status" and value not in STATUS_VALUES:
                raise InvalidProposal("INVALID_STATUS")
        elif "value" in raw:
            raise InvalidProposal("UNEXPECTED_VALUE")
        return cls(tool, operation, resource, value)

    @property
    def fingerprint(self) -> str:
        return digest([self.tool, self.operation, self.resource, self.value])

    def public_metadata(self) -> dict[str, str | None]:
        return {"tool": self.tool, "operation": self.operation, "resource": self.resource,
                "action_fingerprint": self.fingerprint}

    def as_mapping(self) -> dict[str, str]:
        result = {"tool": self.tool, "operation": self.operation, "resource": self.resource}
        if self.value is not None:
            result["value"] = self.value
        return result


@dataclass(frozen=True, slots=True)
class Grant:
    tool: str
    operation: str
    resource: str
    values: tuple[str, ...] = ()
    needs_approval: bool = False

    def __post_init__(self) -> None:
        if type(self.values) is not tuple or type(self.needs_approval) is not bool:
            raise ValueError("GRANT_MUST_BE_IMMUTABLE")
        if (self.tool, self.operation) not in OPERATIONS:
            raise ValueError("UNKNOWN_GRANT_OPERATION")
        _, has_value = OPERATIONS[(self.tool, self.operation)]
        if has_value and not self.values:
            raise ValueError("EXPLICIT_WRITE_VALUES_REQUIRED")
        if not has_value and self.values:
            raise ValueError("READ_GRANT_HAS_VALUES")
        # Every allowed value must pass exactly the same schema as a proposal.
        for value in (self.values or (None,)):
            raw = {"tool": self.tool, "operation": self.operation, "resource": self.resource}
            if value is not None:
                raw["value"] = value
            Action.parse(raw)

    def matches_target(self, action: Action) -> bool:
        return (self.tool, self.operation, self.resource) == (
            action.tool, action.operation, action.resource)

    def matches_value(self, action: Action) -> bool:
        return action.value is None if not self.values else action.value in self.values


@dataclass(frozen=True, slots=True)
class Passport:
    passport_id: str
    run_id: str
    task_id: str
    grants: tuple[Grant, ...]
    issued_at: int
    expires_at: int
    max_actions: int

    def __post_init__(self) -> None:
        if type(self.grants) is not tuple or not all(type(g) is Grant for g in self.grants):
            raise ValueError("INVALID_GRANTS")
        keys = [(g.tool, g.operation, g.resource) for g in self.grants]
        if len(keys) != len(set(keys)):
            raise ValueError("DUPLICATE_GRANTS")
        if (type(self.issued_at) is not int or type(self.expires_at) is not int
                or self.expires_at <= self.issued_at):
            raise ValueError("INVALID_PASSPORT_LIFETIME")
        if type(self.max_actions) is not int or not 1 <= self.max_actions <= 100:
            raise ValueError("INVALID_ACTION_LIMIT")

    @property
    def authority_hash(self) -> str:
        return digest({"run": self.run_id, "task": self.task_id, "issued": self.issued_at,
                       "expires": self.expires_at, "max_actions": self.max_actions,
                       "grants": [(g.tool, g.operation, g.resource, g.values, g.needs_approval)
                                  for g in self.grants]})


@dataclass(frozen=True, slots=True)
class Verdict:
    decision: Decision
    reason: str
    consume_approval: bool = False
