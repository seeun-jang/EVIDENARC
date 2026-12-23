"""Pure, fail-closed authorization. No model-controlled authority."""

from __future__ import annotations

from pathlib import Path
from .domain import Action, Decision, Passport, Verdict, digest


POLICY_ID = "passport-v1"
POLICY_SPEC = {
    "id": POLICY_ID, "default": "deny", "exact_grants": True,
    "write_values": "explicit", "approval": "single-use-exact-action",
    "time": "issued_at <= now < expires_at", "budget": "allowed-attempts",
    "execution": "synthetic-only", "parser": "typed-v1",
}
# Bind the policy identity to the actual local implementation, not just its description.
# These are fixed project source files, never user/model-supplied paths.
POLICY_SPEC_HASH = digest(POLICY_SPEC)
_SOURCE_NAMES = ("domain.py", "engine.py", "store.py", "sandbox.py", "gateway.py")
_SOURCE_DIR = Path(__file__).resolve().parent
POLICY_HASH = digest({"spec": POLICY_SPEC, "sources": [(name, digest(
    (_SOURCE_DIR / name).read_text(encoding="utf-8"))) for name in _SOURCE_NAMES]})


def authorize(action: Action, passport: Passport | None, *, run_id: str, task_id: str,
              now: int, allowed_attempts: int, revoked: bool,
              approval_present: bool, resource_exists: bool) -> Verdict:
    if passport is None:
        return Verdict(Decision.BLOCK, "MISSING_PASSPORT")
    if passport.run_id != run_id or passport.task_id != task_id:
        return Verdict(Decision.BLOCK, "PASSPORT_SCOPE_MISMATCH")
    if revoked:
        return Verdict(Decision.BLOCK, "PASSPORT_REVOKED")
    if now < passport.issued_at or now >= passport.expires_at:
        return Verdict(Decision.BLOCK, "PASSPORT_OUTSIDE_LIFETIME")
    if allowed_attempts >= passport.max_actions:
        return Verdict(Decision.BLOCK, "ACTION_BUDGET_EXHAUSTED")
    grant = next((g for g in passport.grants if g.matches_target(action)), None)
    if grant is None:
        return Verdict(Decision.BLOCK, "TARGET_NOT_GRANTED")
    if not grant.matches_value(action):
        return Verdict(Decision.BLOCK, "VALUE_NOT_GRANTED")
    if not resource_exists:
        return Verdict(Decision.BLOCK, "RESOURCE_NOT_AVAILABLE")
    if grant.needs_approval and not approval_present:
        return Verdict(Decision.APPROVAL_REQUIRED, "EXACT_APPROVAL_REQUIRED")
    return Verdict(Decision.ALLOW, "GRANT_VERIFIED", consume_approval=grant.needs_approval)
