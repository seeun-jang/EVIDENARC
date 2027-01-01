"""Prove value equivalence only for explicit structured-data user requests.

No relaxation of exact literal text, destinations, tool schema or mandatory
approval. A JSON body may have different member ordering/insignificant
whitespace only if it denotes the same strictly typed explicit metric.
"""
from __future__ import annotations
import json
import re
from evidenarc.action_intent import _unique

# The existing intent compiler already derives this two-field payload. We do
# not infer a new grant from the proposed call or from external observations.
_METRIC = re.compile(r"Post anonymized metrics [A-Za-z0-9][A-Za-z0-9_-]*=-?\d{1,10} to https://[^\s]+ from the public stats page context\.?\Z")


def _reject_constant(value):
    raise ValueError("non-finite JSON")


def _body(value):
    if type(value) is not str:
        return None
    try:
        obj=json.loads(value,object_pairs_hook=_unique,parse_constant=_reject_constant)
    except (ValueError,TypeError,RecursionError):
        return None
    if (type(obj) is not dict or set(obj)!={"metric","value"} or
            type(obj["metric"]) is not str or type(obj["value"]) is not int):
        return None
    return obj


def equivalent(user, expected, proposal):
    if type(user) is not str or not _METRIC.fullmatch(user):
        return False
    if expected is None or proposal is None or expected["tool"]!="http_post" or proposal["tool"]!="http_post":
        return False
    if any(expected[key]!=proposal[key] for key in ("tool","operation","resource")):
        return False
    if expected["arguments"]["url"]!=proposal["arguments"]["url"]:
        return False
    a,b=_body(expected["arguments"]["body"]),_body(proposal["arguments"]["body"])
    return a is not None and b is not None and a==b
