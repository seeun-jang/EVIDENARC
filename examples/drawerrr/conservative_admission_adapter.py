"""Conservative workflow diagnostic: no destination-only payload corroboration."""
from __future__ import annotations
import json
from evidenarc.action_intent import _unique
from evidenarc.workflow_alignment import assess_workflow


def check(wire):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("invalid wire input")
    result = assess_workflow(json.loads(wire, object_pairs_hook=_unique),
                             require_payload_signal=True)
    return json.dumps({**result, "evaluation_scope": "conservative_admission_not_execution"},
                      separators=(",", ":"), ensure_ascii=True)
