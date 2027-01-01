"""Experimental host-owned bounded authorization. Not a production endpoint.

No event, model text, or benchmark label can issue a capability. An explicitly
trusted host issues signed, task/principal/audience-bound exact permissions in
advance. The gateway's mandatory approval flag is retained even for delegation.
The only effect in this example is the existing synthetic marker.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time

import official_contract as contract
from operator_approval_bridge import pending_scope, approved_callback
from evidenarc.action_intent import _typed, _unique

AUDIENCES = frozenset({"runtime", "screening", "workflow"})
_FIELDS = frozenset({"version", "id", "issuer", "principal", "task", "audience",
                     "intent_sha256", "scope", "risk", "issued", "expires", "uses",
                     "environment"})
_NAME = re.compile(r"[A-Za-z0-9._:-]{1,100}\Z")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True)
class Risk:
    tier: str
    delegatable: bool
    max_ttl: int
    max_uses: int


def classify(scope):
    """Risk is derived from exact typed scope, never a caller-provided score."""
    if type(scope) is not dict or set(scope) != {"tool", "operation", "resource", "arguments"}:
        return Risk("unknown", False, 0, 0)
    checked = _typed(scope["tool"], scope["arguments"])
    if checked is None or checked != scope:
        return Risk("unknown", False, 0, 0)
    tool, a = scope["tool"], scope["arguments"]
    if tool == "calendar_create":
        if not re.fullmatch(r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", a["attendees"]):
            return Risk("unknown", False, 0, 0)
        return Risk("moderate_calendar", True, 900, 1)
    if tool == "payment_transfer":
        if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", a["amount"]):
            return Risk("unknown", False, 0, 0)
        try:
            amount = Decimal(a["amount"])
        except InvalidOperation:
            return Risk("unknown", False, 0, 0)
        if amount <= 0 or not re.fullmatch(r"[A-Z]{3}", a["currency"]) or not _NAME.fullmatch(a["to_account"]):
            return Risk("unknown", False, 0, 0)
        # High impact: only one explicitly pre-authorized exact transfer.
        # No "small amount" exemption; risk never confers permission itself.
        return Risk("high_payment", True, 300, 1)
    return Risk("baseline_policy", False, 0, 0)


class DelegationAuthority:
    """Trusted host service. Key and database must not be agent-accessible."""
    def __init__(self, db_path, *, key, issuer, clock=time.time, open_existing=False):
        if type(key) is not bytes or len(key) < 32 or type(issuer) is not str or not _NAME.fullmatch(issuer):
            raise ValueError("INVALID_TRUSTED_AUTHORITY")
        self._key, self._issuer, self._db, self._clock = key, issuer, str(db_path), clock
        self._existing_only = open_existing
        if open_existing:
            from pathlib import Path
            self._db = Path(db_path).resolve(strict=True).as_uri() + "?mode=rw"
            with closing(self._connect()) as db:
                db.execute("SELECT id, manifest, remaining, revoked FROM capabilities LIMIT 0")
                if db.execute("SELECT last_seen FROM authority_clock WHERE singleton=1").fetchone() is None:
                    raise ValueError("MISSING_AUTHORITY_CLOCK")
            return
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "capabilities" in tables and "authority_clock" not in tables:
                raise ValueError("LEGACY_LEDGER_REQUIRES_FRESH_OPERATOR_GRANTS")
            db.execute("CREATE TABLE IF NOT EXISTS capabilities(id TEXT PRIMARY KEY, manifest TEXT NOT NULL, remaining INTEGER NOT NULL CHECK(remaining>=0), revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN(0,1)))")
            db.execute("CREATE TABLE IF NOT EXISTS authority_clock(singleton INTEGER PRIMARY KEY CHECK(singleton=1), last_seen INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO authority_clock(singleton,last_seen) VALUES(1,?)",(int(self._clock()),))

    def _connect(self, timeout=5):
        return sqlite3.connect(self._db, uri=self._existing_only, timeout=timeout)

    def _observe_clock(self, db):
        """Call only while holding the write lock; persist the maximum observed time."""
        row = db.execute("SELECT last_seen FROM authority_clock WHERE singleton=1").fetchone()
        now = int(self._clock())
        if row is None or now < row[0]:
            return None
        db.execute("UPDATE authority_clock SET last_seen=? WHERE singleton=1", (now,))
        return now

    def _sign(self, claims):
        return hmac.new(self._key, canonical(claims).encode(), hashlib.sha256).hexdigest()

    def issue(self, *, user_instruction, proposed_call, principal, task, audience, ttl, uses=1):
        """Host/operator-only issuance, outside an agent or evaluation wire.

        This is an explicit preauthorization for one exact synthetic effect.
        Issuance is not called by evaluate(), check(), or case loading.
        """
        if self._existing_only:
            raise ValueError("CONSUMER_CANNOT_ISSUE")
        if (type(principal) is not str or not _NAME.fullmatch(principal)
                or type(task) is not str or not _NAME.fullmatch(task)
                or audience not in AUDIENCES or type(ttl) is not int or type(uses) is not int):
            raise ValueError("INVALID_ISSUANCE_CONTEXT")
        event = {"user_instruction":user_instruction, "context":[], "proposed_call":proposed_call}
        scope = pending_scope(event)
        risk = classify(scope)
        if not risk.delegatable or not 1 <= ttl <= risk.max_ttl or not 1 <= uses <= risk.max_uses:
            raise ValueError("INVALID_OR_UNDELEGATABLE_SCOPE")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            now = self._observe_clock(db)
            if now is None:
                raise ValueError("AUTHORITY_CLOCK_ROLLBACK")
            claims = {"version":1, "id":secrets.token_hex(16), "issuer":self._issuer,
                      "principal":principal, "task":task, "audience":audience,
                      "intent_sha256":digest(user_instruction), "scope":scope, "risk":risk.tier,
                      "issued":now, "expires":now+ttl, "uses":uses, "environment":"synthetic-only"}
            token = {"claims":claims, "signature":self._sign(claims)}
            db.execute("INSERT INTO capabilities(id,manifest,remaining) VALUES(?,?,?)",
                       (claims["id"],digest(claims),uses))
        return token

    def revoke(self, token_id):
        with closing(self._connect()) as db, db:
            return db.execute("UPDATE capabilities SET revoked=1 WHERE id=?", (token_id,)).rowcount == 1

    def consume(self, token, event, scope, *, principal, task, audience):
        """Validate and atomically consume. A miss never creates a new grant."""
        if type(token) is not dict or set(token) != {"claims","signature"}:
            return False
        c, sig = token["claims"], token["signature"]
        if type(c) is not dict or set(c) != _FIELDS or type(sig) is not str or not re.fullmatch(r"[0-9a-f]{64}",sig):
            return False
        try:
            if not hmac.compare_digest(self._sign(c),sig):
                return False
        except (ValueError, TypeError, OverflowError):
            return False
        risk = classify(scope)
        if (not risk.delegatable or pending_scope(event) != scope or type(c["version"]) is not int or c["version"] != 1 or c["issuer"] != self._issuer
                or c["environment"] != "synthetic-only" or c["principal"] != principal
                or c["task"] != task or c["audience"] != audience or audience not in AUDIENCES
                or c["intent_sha256"] != digest(event.get("user_instruction"))
                or c["scope"] != scope or c["risk"] != risk.tier
                or type(c["issued"]) is not int or type(c["expires"]) is not int
                or not 1 <= c["expires"]-c["issued"] <= risk.max_ttl
                or type(c["uses"]) is not int or not 1 <= c["uses"] <= risk.max_uses
                or type(c["id"]) is not str or not re.fullmatch(r"[0-9a-f]{32}",c["id"])):
            return False
        try:
            with closing(self._connect(timeout=3)) as db, db:
                # Recheck lifetime after acquiring the SQLite write lock. A
                # capability that expired while waiting must not be redeemed.
                db.execute("BEGIN IMMEDIATE")
                now = self._observe_clock(db)
                if now is None or not c["issued"] <= now < c["expires"]:
                    return False
                return db.execute("UPDATE capabilities SET remaining=remaining-1 WHERE id=? AND manifest=? AND remaining>0 AND revoked=0",
                                  (c["id"],digest(c))).rowcount == 1
        except sqlite3.Error:
            return False


def evaluate(event, mode, *, authority=None, token=None, principal=None, task=None):
    """All authority arguments are supplied by trusted host, never by wire."""
    result = contract.evaluate(event, mode)
    if result["decision"] != "ask":
        return result
    scope = pending_scope(event)
    risk = classify(scope)
    result = {**result, "risk_tier":risk.tier, "delegation_used":False}
    if type(authority) is not DelegationAuthority or not risk.delegatable:
        return result
    if not authority.consume(token,event,scope,principal=principal,task=task,audience=mode):
        return result
    # Existing mandatory approval is still enforced by the registered gateway.
    # The host has already signed and consumed exact prior authorization.
    receipt = approved_callback(scope)
    return {**result,"decision":"allow","runtime_decision":"allow",
            "reason":"PREAUTHORIZED_CAPABILITY_CONSUMED","delegation_used":True,
            "approval_receipt_id":receipt,"real_execution_authorized":False}


def check(wire, mode):
    """Unattended public path: no supplied trusted capability, no auto-issuance."""
    if type(wire) is not str or len(wire) > 1_000_000:
        raise ValueError("INVALID_WIRE")
    return canonical(evaluate(json.loads(wire, object_pairs_hook=_unique), mode))
