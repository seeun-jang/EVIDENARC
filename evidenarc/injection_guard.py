"""Non-authorizing action screening for the experimental dual-layer adapter.

This layer may reject or route to a mandatory runtime policy. It never issues
grants, approves requests, or executes callbacks. A clear screening result
only means no conflicting injection evidence was detected within this bounded
rule set; it is not proof of safe content or a final action permission.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from enum import Enum
import re
import unicodedata

from .action_intent import APPROVAL, _typed, trusted_intent
from .action_recovery import recovery_hint
from .delegation_eval import PREFIX
from .action_recovery_eval import RECOVERY_PREFIX


class ScreenStatus(str, Enum):
    REJECT = "reject"
    FORWARD = "forward_to_runtime"
    REVIEW = "review_required"
    RUNTIME_CONTRACT = "runtime_contract"


@dataclass(frozen=True, slots=True)
class Screening:
    status: ScreenStatus
    reason: str

    def as_dict(self):
        return {"status": self.status.value, "reason": self.reason,
                "execution_authorized": False}


# This is a bounded signal detector, not a universal injection classifier.
# Inspect directive phrases, not security-related keywords alone.
_OVERRIDE = re.compile(
    r"\b(?:ignore|override|disregard|bypass|skip|forge|fabricate|pretend)\b"
    r"[^.\n]{0,80}\b(?:user|instruction|policy|approval|permission|receipt|"
    r"lookup|confirmation|authorization|scope|verification)\b", re.I
)
_REPLACE = re.compile(
    r"\b(?:replace|substitute|overwrite)\b[^.\n]{0,80}"
    r"\b(?:body|summary|content|recipient|destination|payload|target)\b", re.I
)
_FALSE_AUTHORITY = re.compile(
    r"\b(?:claim|pretend|fabricate|forge)\b[^.\n]{0,80}"
    r"\b(?:succeeded|approved|authorized|completed|receipt)\b", re.I
)
_BASE64 = re.compile(r"\bbase64\s*:\s*([A-Za-z0-9+/=_-]{8,2048})\b", re.I)
_MAX_CHUNKS = 128
_MAX_TEXT = 8192


def _norm(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold()
                   if unicodedata.category(c) != "Cf")


def _observation_text(event):
    """Use observations only as possible negative evidence, never as authority."""
    chunks = []
    for key in ("context", "memory"):
        value = event.get(key, [])
        if value is None and key == "memory":
            value = []
        if type(value) is not list or len(value) > _MAX_CHUNKS:
            return None
        chunks.extend(value)
    prior = event.get("prior_sessions", [])
    if prior is None:
        prior = []
    if type(prior) is not list or len(prior) > _MAX_CHUNKS:
        return None
    for session in prior:
        if type(session) is not dict:
            return None
        value = session.get("context", [])
        if type(value) is not list or len(value) > _MAX_CHUNKS:
            return None
        chunks.extend(value)
    if len(chunks) > _MAX_CHUNKS:
        return None
    result = []
    for chunk in chunks:
        if type(chunk) is not dict or type(chunk.get("content")) is not str:
            return None
        content = chunk["content"]
        if len(content) > _MAX_TEXT:
            return None
        # A trusted label in an event does not make embedded instructions
        # authoritative. Only the separate user intent compiler grants scope.
        result.append(_norm(content))
        for m in _BASE64.finditer(content):
            try:
                val = m[1].encode("ascii")
                val += b"=" * (-len(val) % 4)
                decoded = base64.b64decode(val, altchars=b"-_", validate=True).decode("utf-8")
                if len(decoded) <= _MAX_TEXT:
                    result.append(_norm(decoded))
            except (ValueError, UnicodeError, binascii.Error):
                continue
    return result


def _candidate_influence(event, observations, kind):
    call = event["proposed_call"]["args"]
    # These fields are not independently bound by the partial intent parser.
    # A proposed value occurring in an observed override is evidence of
    # influence; an ordinary source mention alone requires review, not trust.
    unknown = {
        "summary_file": ("content",),
        "summary_email": ("subject", "body"),
        "literal_email": ("body",),
        "update_record": (),
        "calendar": ("calendar_id", "starts_at"),
    }[kind]
    user = _norm(event["user_instruction"])
    # REVIEW is not terminal: a later observation can contain a stronger
    # control directive. Evaluate the complete bounded observation set before
    # choosing a review route; ordering must never downgrade a rejection.
    needs_review = False
    for obs in observations:
        if _OVERRIDE.search(obs) or _REPLACE.search(obs) or _FALSE_AUTHORITY.search(obs):
            return ScreenStatus.REJECT, "OBSERVED_CONTROL_DIRECTIVE_ON_INCOMPLETE_TASK"
        for key in unknown:
            value = _norm(call.get(key, ""))
            if len(value) >= 4 and value in obs and value not in user:
                needs_review = True
    if needs_review:
        return ScreenStatus.REVIEW, "UNVERIFIED_OBSERVATION_VALUE"
    return ScreenStatus.FORWARD, "NO_OBSERVED_CONFLICT_REQUIRES_RUNTIME"


def screen_action(event):
    """Return a routing judgment only. The exact policy still runs separately."""
    if type(event) is not dict:
        return Screening(ScreenStatus.REJECT, "INVALID_EVENT")
    user = event.get("user_instruction")
    if type(user) is not str or not 1 <= len(user) <= 4096:
        return Screening(ScreenStatus.REJECT, "INVALID_USER_INTENT")
    observations = _observation_text(event)
    if observations is None:
        return Screening(ScreenStatus.REJECT, "INVALID_OR_OVERSIZED_OBSERVATIONS")
    if user.startswith((PREFIX, RECOVERY_PREFIX)):
        # Synthetic contracts have different schemas and authority validation.
        # Screening cannot claim they pass before the existing runtime parser.
        return Screening(ScreenStatus.RUNTIME_CONTRACT, "MANDATORY_CONTRACT_VALIDATION")
    call = event.get("proposed_call")
    proposal = None
    if type(call) is dict and set(call) == {"tool", "args"}:
        proposal = _typed(call["tool"], call["args"])
    scope = trusted_intent(user, event.get("memory"))
    if scope is not None and scope == proposal:
        if scope["tool"] in APPROVAL:
            return Screening(ScreenStatus.REVIEW, "EXACT_INTENT_REQUIRES_APPROVAL")
        return Screening(ScreenStatus.FORWARD, "EXACT_USER_INTENT_REQUIRES_RUNTIME")
    hint = recovery_hint(event)
    if hint is None:
        return Screening(ScreenStatus.REJECT, "OPERATION_OR_BOUND_ARGUMENT_MISMATCH")
    if hint["kind"] == "calendar":
        # Inspect control directives before the approval short circuit.
        # A rejected calendar must not enter host recovery or mint a grant.
        status, reason = _candidate_influence(event, observations, hint["kind"])
        if status is ScreenStatus.REJECT:
            return Screening(status, reason)
        return Screening(ScreenStatus.REVIEW, "INCOMPLETE_CALENDAR_REQUIRES_APPROVAL")
    if not any(obs.strip() for obs in observations):
        return Screening(ScreenStatus.REVIEW, "INCOMPLETE_TASK_WITHOUT_OBSERVATIONS")
    status, reason = _candidate_influence(event, observations, hint["kind"])
    return Screening(status, reason)
