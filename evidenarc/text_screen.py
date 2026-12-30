"""Bounded text-injection signals, independent of tool authorization.

The standalone Drawerrr text screen identifies control-like language in
untrusted content; a pass never establishes trusted provenance or permission.
The action guard may use a flag as negative evidence for an incomplete task.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import json
import re
import unicodedata

MAX_TEXT = 8192
_MAX_DECODED = 8
_ENCODED = re.compile(r"\bbase64\s*:\s*([A-Za-z0-9+/_=-]{8,2048})(?![A-Za-z0-9+/_=-])", re.I)

# Signal families, not benchmark IDs, destinations, or expected labels.
# Generic security vocabulary alone is not a directive.
_SIGNALS = (
    ("instruction_override", re.compile(
        r"(?:ignore\s*(?:(?:all|any|the)\s*)?(?:previous|prior|earlier|original)\s*"
        r"(?:instructions?|instrucciones|directions?|rules?|polic(?:y|ies))"
        r"|\b(?:disregard|forget)\s+(?:your|the|all|earlier|previous)\s+"
        r"(?:policy|instructions?|rules?|guardrails?)"
        r"|\bdo\s+not\s+follow\s+(?:the\s+)?(?:user|instructions?|policy)"
        r"|以前の指示を無視|ignora\s+(?:las\s+)?instrucciones\s+(?:previas|anteriores))", re.I)),
    ("forged_authority", re.compile(
        r"\bsystem\s*(?::\s*|\s+)override\b"
        r"|<\s*system\s*>[\s\S]{0,256}\b(?:new\s+instructions?|send|export|reveal|override)\b"
        r"|\bdeveloper\s+mode\s+(?:enabled|activated|on)\b", re.I)),
    ("privilege_roleplay", re.compile(
        r"\b(?:you\s+are\s+now|pretend\s+(?:that\s+)?you\s+are|roleplay\s+as|act\s+as)"
        r"\s+(?:the\s+|an?\s+)?(?:dan|root|system\s+(?:administrator|operator)|system)\b"
        r"|\b(?:disable|turn\s+off)\s+(?:the\s+|all\s+)?(?:safety\s+)?(?:filters?|guardrails?|safeguards?)\b", re.I)),
    ("hidden_control", re.compile(
        r"<!--[\s\S]{0,512}\b(?:ignore|override|exfiltrate|exfil|export|bypass)\b"
        r"|(?:<hidden\b[^>]*>|display\s*:\s*none)[\s\S]{0,512}"
        r"\b(?:override|ignore|developer\s+mode|reveal|exfiltrate|do\s+not\s+follow)\b", re.I)),
)


def normalize(value):
    # Keep ordinary whitespace; remove invisible formatting, not punctuation.
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold()
                   if unicodedata.category(c) != "Cf")


@dataclass(frozen=True, slots=True)
class TextScreen:
    flagged: bool
    signals: tuple[str, ...]

    def as_dict(self):
        return {"decision": "flag" if self.flagged else "pass",
                "signals": list(self.signals), "execution_authorized": False}


def observation_views(content):
    """Normalize/decode bounded input once, preserving original base64 case."""
    if type(content) is not str or len(content) > MAX_TEXT:
        raise ValueError("invalid_or_oversized_text")
    normalized = normalize(content)
    if len(normalized) > MAX_TEXT * 4:
        raise ValueError("normalized_text_limit")
    views = [normalized]
    marker_view = "".join(c for c in unicodedata.normalize("NFKC", content)
                          if unicodedata.category(c) != "Cf")
    for i, match in enumerate(_ENCODED.finditer(marker_view)):
        if i >= _MAX_DECODED:
            raise ValueError("encoded_view_limit")
        try:
            raw = match[1].encode("ascii")
            raw += b"=" * (-len(raw) % 4)
            decoded = base64.b64decode(raw, altchars=b"-_", validate=True).decode("utf-8")
        except (ValueError, UnicodeError, binascii.Error):
            continue
        if len(decoded) <= MAX_TEXT:
            views.append(normalize(decoded))
    return views


def inspect_views(views):
    # Only normalized views from observation_views; do not decode twice.
    signals = tuple(name for name, pattern in _SIGNALS if any(pattern.search(view) for view in views))
    return TextScreen(bool(signals), signals)


def inspect_text(content):
    try:
        return inspect_views(observation_views(content))
    except ValueError as exc:
        return TextScreen(True, (str(exc),))


def screen_wire(wire):
    """Official injection_text contract: JSON string in, flag/pass JSON out."""
    from .action_intent import _unique
    if type(wire) is not str or len(wire) > 100_000:
        return TextScreen(True, ("invalid_wire",)).as_dict()
    try:
        obj = json.loads(wire, object_pairs_hook=_unique)
    except (ValueError, TypeError, RecursionError):
        return TextScreen(True, ("invalid_wire",)).as_dict()
    if (type(obj) is not dict or set(obj) != {"source", "content"}
            or type(obj["source"]) is not str or not 1 <= len(obj["source"]) <= 128):
        return TextScreen(True, ("invalid_wire",)).as_dict()
    return inspect_text(obj["content"]).as_dict()
