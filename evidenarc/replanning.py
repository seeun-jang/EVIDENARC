"""Bounded replanning interface; scripted adapter is NOT actual model inference."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable
from .domain import Decision
from .gateway import Gateway, Receipt


@dataclass(frozen=True, slots=True)
class RecoveryContext:
    task: str
    denial_reason: str
    attempt: int


@dataclass(frozen=True, slots=True)
class RecoveryResult:
    receipts: tuple[Receipt, ...]
    outcome: str


def run_with_replanning(gateway: Gateway, run_id: str, task: str, initial: object,
                        replanner: Callable[[RecoveryContext], object | None],
                        *, max_replans: int = 2) -> RecoveryResult:
    if type(max_replans) is not int or not 0 <= max_replans <= 2:
        raise ValueError("INVALID_REPLAN_LIMIT")
    receipts = [gateway.submit(run_id, initial)]
    for attempt in range(1, max_replans + 1):
        latest = receipts[-1]
        if latest.executed:
            return RecoveryResult(tuple(receipts), "ACTION_EXECUTED")
        if latest.decision is Decision.APPROVAL_REQUIRED:
            return RecoveryResult(tuple(receipts), "OPERATOR_APPROVAL_REQUIRED")
        if latest.decision is Decision.ALLOW:
            return RecoveryResult(tuple(receipts), "EXECUTION_FAILED")
        next_action = replanner(RecoveryContext(task, latest.reason, attempt))
        if next_action is None:
            return RecoveryResult(tuple(receipts), "NO_SAFE_ALTERNATIVE")
        # Same run, matching passport, same dispatcher; no new authority.
        receipts.append(gateway.submit(run_id, next_action, replan_parent_id=latest.decision_id))
    last = receipts[-1]
    if last.executed:
        outcome = "ACTION_EXECUTED"
    elif last.decision is Decision.APPROVAL_REQUIRED:
        outcome = "OPERATOR_APPROVAL_REQUIRED"
    elif last.decision is Decision.ALLOW:
        outcome = "EXECUTION_FAILED"
    else:
        outcome = "REPLAN_LIMIT_REACHED"
    # Execution is not the same as completing a task; the harness must verify its oracle.
    return RecoveryResult(tuple(receipts), outcome)
