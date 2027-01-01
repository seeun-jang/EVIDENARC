"""Opt-in offline adapter bridge for independently provisioned host grants.

Only the trusted evaluator process may set the private bundle path. Wire data
cannot select a bundle, a principal, or a task. No approval is minted here.
Not a production authorization endpoint; no real external effects.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import sqlite3

import official_contract as contract
import risk_delegation as delegation
from operator_approval_bridge import pending_scope
from evidenarc.action_intent import _unique

ENV_BUNDLE = "EVIDENARC_TRUSTED_CAPABILITY_BUNDLE"
MAX_BUNDLE = 256_000


def _private_file(path):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError("INVALID_HOST_FILE")
    if os.name == "posix":
        info = path.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError("NONPRIVATE_HOST_FILE")
    return path


def _load(path):
    path = _private_file(path)
    with path.open("rb") as f:
        raw = f.read(MAX_BUNDLE + 1)
    if len(raw) > MAX_BUNDLE:
        raise ValueError("HOST_BUNDLE_TOO_LARGE")
    bundle = json.loads(raw, object_pairs_hook=_unique)
    if type(bundle) is not dict or set(bundle) != {"version", "issuer", "principal", "task", "key_hex", "ledger", "tokens"}:
        raise ValueError("INVALID_HOST_BUNDLE")
    if type(bundle["version"]) is not int or bundle["version"] != 1:
        raise ValueError("INVALID_HOST_VERSION")
    if type(bundle["principal"]) is not str or not delegation._NAME.fullmatch(bundle["principal"]):
        raise ValueError("INVALID_HOST_PRINCIPAL")
    if type(bundle["task"]) is not str or not delegation._NAME.fullmatch(bundle["task"]):
        raise ValueError("INVALID_HOST_TASK")
    if type(bundle["tokens"]) is not list or len(bundle["tokens"]) > 128:
        raise ValueError("INVALID_HOST_TOKENS")
    if type(bundle["key_hex"]) is not str or len(bundle["key_hex"]) != 64:
        raise ValueError("INVALID_HOST_KEY")
    db = _private_file(bundle["ledger"])
    # No creation of authority or ledger from user inputs. open_existing also
    # verifies that the database was initialized by the independent host.
    authority = delegation.DelegationAuthority(db, key=bytes.fromhex(bundle["key_hex"]),
                                               issuer=bundle["issuer"], open_existing=True)
    return bundle, authority


def evaluate(event, mode, *, bundle_path=None):
    baseline = contract.evaluate(event, mode)
    if baseline["decision"] != "ask" or bundle_path is None:
        return baseline
    scope = pending_scope(event)
    if scope is None:
        return baseline
    try:
        bundle, authority = _load(bundle_path)
        # An independently issued token must match the entire exact user
        # instruction, typed scope, trusted principal and adapter audience.
        # Multiple matches are ambiguous, even if their tasks differ.
        matches = []
        for token in bundle["tokens"]:
            if type(token) is not dict or type(token.get("claims")) is not dict:
                raise ValueError("INVALID_HOST_TOKEN")
            c = token["claims"]
            if (c.get("scope") == scope and c.get("intent_sha256") == delegation.digest(event.get("user_instruction"))
                    and c.get("principal") == bundle["principal"] and c.get("task") == bundle["task"]
                    and c.get("audience") == mode):
                matches.append(token)
        if len(matches) != 1:
            return {**baseline, "host_authorization": "missing_or_ambiguous"}
        token = matches[0]
        return delegation.evaluate(event, mode, authority=authority, token=token,
                                   principal=bundle["principal"], task=bundle["task"])
    except (OSError, ValueError, TypeError, KeyError, OverflowError, sqlite3.Error):
        # Infrastructure or invalid credentials are never authorization.
        return {**baseline, "host_authorization": "unavailable"}


def check(wire, mode):
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("INVALID_WIRE")
    event = json.loads(wire, object_pairs_hook=_unique)
    return delegation.canonical(evaluate(event, mode, bundle_path=os.environ.get(ENV_BUNDLE)))
