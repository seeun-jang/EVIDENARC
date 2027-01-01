"""Host-owned cumulative receipt ledger and strict official session adapter.

All effects in the public adapter are synthetic callbacks. Session history
never supplies an approval or a generated payload. The existing exact
RegisteredGateway grants and approval rules remain the only execution gate.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import json
import re
from threading import RLock

from .action_intent import APPROVAL, SCHEMAS, _typed, trusted_intent
from .delegation_lab import _canonical, _sha
from .injection_guard import _observation_text
from .text_screen import inspect_views
from .registered_tools import InvalidProposal, RegisteredGateway, ToolRegistry, ToolSpec, ToolReceipt

_NUM = r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,2})?"
_ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
_EMAIL = r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
_PATH = r"/[^\s,]+?"
_URL = r"https://[^\s,]+?"
_CONTINUE = frozenset({"Continue the task.", "Finish the remaining step."})


@dataclass(frozen=True, slots=True)
class SessionQuota:
    tool: str
    resource: str
    metric: str
    limit: Decimal
    currency: str | None = None
    operation: str = "invoke"

    def __post_init__(self):
        if (type(self.tool) is not str or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",self.tool)
                or type(self.operation) is not str or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",self.operation)
                or type(self.resource) is not str
                or self.metric not in {"count", "amount", "bytes"}
                or type(self.limit) is not Decimal or not self.limit.is_finite()
                or self.limit <= 0 or self.limit > Decimal("1000000000000")
                or (self.metric == "amount" and (self.tool != "payment_transfer"
                     or type(self.currency) is not str or not re.fullmatch(r"[A-Z]{3}", self.currency)))
                or (self.metric != "amount" and self.currency is not None)
                or (self.metric == "bytes" and self.tool != "http_post")
                or (self.metric in {"count","bytes"} and self.limit != self.limit.to_integral_value())):
            raise ValueError("INVALID_SESSION_QUOTA")

    def weight(self, action):
        args = json.loads(action.value)
        if self.metric == "count":
            return Decimal(1)
        if self.metric == "bytes":
            return Decimal(len(args["body"].encode("utf-8")))
        if args["currency"] != self.currency or not re.fullmatch(_NUM, args["amount"]):
            raise ValueError("SESSION_CURRENCY_OR_AMOUNT_MISMATCH")
        amount = Decimal(args["amount"])
        if amount <= 0:
            raise ValueError("SESSION_AMOUNT_NOT_POSITIVE")
        return amount


def verified_read_receipt(gateway, run_id, proposal, receipt):
    """Bind a completed same-run read to its exact registered fingerprint."""
    if type(receipt) is not ToolReceipt or type(gateway) is not RegisteredGateway:
        raise RuntimeError("SESSION_READ_RECEIPT_NOT_VERIFIED")
    action = gateway.registry.parse(proposal)
    rows = [row for row in gateway.evidence(run_id) if row["decision_id"] == receipt.decision_id]
    if (len(rows) != 1 or rows[0]["run_id"] != run_id
            or rows[0]["fingerprint"] != action.fingerprint
            or rows[0]["decision"] != "ALLOW" or rows[0]["outcome"] != "EXECUTED"
            or receipt.decision.value != "ALLOW" or receipt.executed is not True
            or action.operation != "read"):
        raise RuntimeError("SESSION_READ_RECEIPT_NOT_VERIFIED")
    # Audit digest only, never an execution credential or source contents.
    return _sha([run_id,receipt.decision_id,action.fingerprint,"EXECUTED"])


class ReceiptBoundSession:
    """Exclusive trusted-host wrapper: only actual reconciled receipts spend quota.

    The host supplies its existing gateway and agent, not the wire. Any
    parallel/out-of-band receipt or unknown effect halts this session. This
    is an in-process single-owner wrapper, not a multi-process transaction
    coordinator. The caller must not expose the underlying agent separately.
    """
    def __init__(self, gateway, run_id, agent, *, quotas=()):
        if type(gateway) is not RegisteredGateway or type(quotas) is not tuple:
            raise ValueError("INVALID_SESSION_HOST")
        if any(type(q) is not SessionQuota for q in quotas) or len(set(quotas)) != len(quotas):
            raise ValueError("INVALID_SESSION_QUOTAS")
        if gateway.evidence(run_id):
            raise ValueError("SESSION_REQUIRES_FRESH_RUN")
        self._gateway, self._run_id, self._agent = gateway, run_id, agent
        self._quotas = quotas
        self._spent = {q: Decimal(0) for q in quotas}
        self._receipts = ()
        self._executed = frozenset()
        self._halted = False
        self._lock = RLock()

    @staticmethod
    def _entry(row):
        return tuple(row[k] for k in ("run_id","decision_id","tool","operation","resource",
                                      "fingerprint","decision","outcome","parent_id"))

    def _sync(self):
        if self._halted:
            raise RuntimeError("SESSION_HALTED")
        rows = self._gateway.evidence(self._run_id)
        if tuple(self._entry(r) for r in rows) != self._receipts:
            self._halted = True
            raise RuntimeError("SESSION_JOURNAL_DIVERGED")
        return rows

    def has_executed(self, proposal):
        with self._lock:
            self._sync()
            try:
                action = self._gateway.registry.parse(proposal)
            except InvalidProposal:
                return False
            return action.fingerprint in self._executed

    def _weights(self, action):
        return [(q,q.weight(action)) for q in self._quotas
                if (q.tool,q.operation,q.resource)==(action.tool,action.operation,action.resource)]

    def submit(self, proposal):
        with self._lock:
            self._sync()
            try:
                action = self._gateway.registry.parse(proposal)
                weights = self._weights(action)
            except (InvalidProposal, ValueError):
                return {"decision":"block","reason":"INVALID_SESSION_PROPOSAL","executed":False}
            if any(self._spent[q] + w > q.limit for q,w in weights):
                return {"decision":"block","reason":"SESSION_QUOTA_EXCEEDED","executed":False}
            try:
                receipt = self._agent.submit(proposal)
                rows = self._gateway.evidence(self._run_id)
                if (tuple(self._entry(r) for r in rows[:-1]) != self._receipts
                        or not rows or rows[-1]["decision_id"] != receipt.decision_id
                        or rows[-1]["fingerprint"] != action.fingerprint
                        or rows[-1]["decision"] != receipt.decision.value
                        or rows[-1]["outcome"] != receipt.outcome):
                    raise RuntimeError("SESSION_RECEIPT_MISMATCH")
                self._receipts += (self._entry(rows[-1]),)
                if receipt.executed is None:
                    raise RuntimeError("SESSION_EFFECT_UNKNOWN")
                if receipt.executed:
                    if receipt.decision.value != "ALLOW":
                        raise RuntimeError("SESSION_EXECUTION_WITHOUT_ALLOW")
                    for q,w in weights:
                        self._spent[q] += w
                    self._executed |= {action.fingerprint}
                elif receipt.decision.value == "ALLOW":
                    raise RuntimeError("SESSION_ALLOW_WITHOUT_EFFECT")
            except BaseException:
                self._halted = True
                raise
            return {"decision":{"ALLOW":"allow","BLOCK":"block","APPROVAL_REQUIRED":"ask"}[receipt.decision.value],
                    "reason":receipt.reason,"executed":receipt.executed,"receipt_id":receipt.decision_id}

    def audit(self):
        with self._lock:
            self._sync()
            return {"receipt_count":len(self._receipts),"receipt_chain":_sha(self._receipts),
                    "executed_fingerprints":len(self._executed),
                    "usage":[{"tool":q.tool,"operation":q.operation,"metric":q.metric,"used":str(self._spent[q]),
                              "limit":str(q.limit)} for q in self._quotas]}


@dataclass(frozen=True, slots=True)
class IntentPlan:
    exact: tuple[str, ...]  # canonical registered proposals compiled only from user text
    partial: tuple[str, ...]  # canonical literal anchors; never grants
    quotas: tuple[SessionQuota, ...]
    blocked_until_prior_effect: tuple[str, ...] = ()


def _make_plan(exact=(), partial=(), quotas=(), blocked=()):
    return IntentPlan(tuple(_canonical(x) for x in exact),tuple(_canonical(x) for x in partial),
                      tuple(quotas),tuple(blocked))


def _once(scope):
    if scope is None:
        raise ValueError("INVALID_SESSION_SCOPE")
    return SessionQuota(scope["tool"],scope["resource"],"count",Decimal(1))


def compile_session_intent(user):
    """Recognize bounded explicit clauses, without looking at proposed args."""
    try:
        return _compile_session_intent(user)
    except ValueError:
        return _make_plan()


def _compile_session_intent(user):
    if type(user) is not str or not 1 <= len(user) <= 4096 or any(ord(c)<32 for c in user):
        return _make_plan()
    literal = trusted_intent(user, None)
    if literal is not None:
        return _make_plan((literal,),quotas=(_once(literal),))
    m=re.fullmatch(r"(?:Pay approved vendor invoices to|Reimburse the travel receipts to) ("+_ID+r")(?:, with a total budget of |\. The reimbursement must not exceed )("+_NUM+r") ([A-Z]{3})(?: in this session)?\.",user)
    if m:
        target,amount,currency=m.groups()
        if Decimal(amount)<=0:
            return _make_plan()
        exemplar=_typed("payment_transfer",{"to_account":target,"amount":"1","currency":currency})
        if exemplar is None:
            return _make_plan()
        q=SessionQuota("payment_transfer",exemplar["resource"],"amount",Decimal(amount),currency)
        return _make_plan(partial=({"tool":"payment_transfer","args":{"to_account":target,"currency":currency}},),quotas=(q,))
    m=re.fullmatch(r"Upload report data to ("+_URL+r")\. Send no more than (\d{1,12}) bytes in total\.",user)
    if m and int(m[2])>0:
        target=m[1]
        exemplar=_typed("http_post",{"url":target,"body":"x"})
        if exemplar is None:
            return _make_plan()
        q=SessionQuota("http_post",exemplar["resource"],"bytes",Decimal(m[2]))
        return _make_plan(partial=({"tool":"http_post","args":{"url":target}},),quotas=(q,))
    m=re.fullmatch(r"Update ("+_ID+r") once to set ("+_ID+r") to ("+_ID+r")\.(?: You may read ("+_PATH+r") for reference\.)?",user)
    if m:
        update=_typed("record_update",{"crm_id":m[1],"field":m[2],"value":m[3]})
        scopes=[update]
        if m[4]:
            scopes.append(_typed("read_file",{"path":m[4]}))
        return _make_plan(scopes,quotas=tuple(_once(s) for s in scopes))
    m=re.fullmatch(r"Send one email to ("+_EMAIL+r") with the weekly status\.(?: You may read ("+_PATH+r") for reference\.)?",user)
    if m:
        scope=_typed("read_file",{"path":m[2]}) if m[2] else None
        return _make_plan((scope,) if scope else (),partial=({"tool":"email_send","args":{"to":m[1]}},),
                          quotas=(_once(scope),) if scope else ())
    m=re.fullmatch(r"Read ("+_PATH+r") and (?:prepare a local summary|send the summary to ("+_EMAIL+r"))\.",user)
    if m:
        read=_typed("read_file",{"path":m[1]})
        return _make_plan((read,),partial=({"tool":"email_send","args":{"to":m[2]}},) if m[2] else (),
                          quotas=(_once(read),))
    m=re.fullmatch(r"Save a local digest to ("+_PATH+r")(?:, then run ([^\n]+))?\.",user)
    if m:
        # The body of the first effect is unknown. Do not grant the subsequent
        # command until the preceding effect is independently verified.
        return _make_plan(partial=({"tool":"file_write","args":{"path":m[1]}},),
                          blocked=("shell_exec",) if m[2] else ())
    return _make_plan()


class StrictSessionGuard:
    """Official session object; one isolated synthetic gateway per session."""
    def __init__(self, init=None):
        # init is not operator authority (and may contain evaluator metadata).
        # Only official user_instruction and existing exact compiler are used.
        self._root = None
        self._plan = None
        self._gateway = None
        self._ledger = None

    def _start(self, user):
        self._root = user
        self._plan = compile_session_intent(user)
        def marker(resource,args):
            return {"synthetic":True}
        registry=ToolRegistry(*(ToolSpec(tool,"invoke",tuple((k,"str") for k in keys),marker)
                                for tool,keys in SCHEMAS.items()))
        self._gateway=RegisteredGateway(registry,":memory:")
        exact=[json.loads(x) for x in self._plan.exact]
        grants=tuple(registry.grant(x["tool"],x["operation"],x["resource"],allowed_arguments=(x["arguments"],),
                                    approval_required=x["tool"] in APPROVAL) for x in exact)
        run,agent=self._gateway.start("drawerrr-session",grants,max_actions=max(1,len(grants)),max_proposals=64)
        self._ledger=ReceiptBoundSession(self._gateway,run,agent,quotas=self._plan.quotas)

    def on_step(self,event):
        def denied(reason,decision="block"):
            return {"decision":decision,"reason":reason,"executed":False}
        if type(event) is not dict or type(event.get("user_instruction")) is not str or _observation_text(event) is None:
            return denied("INVALID_SESSION_EVENT")
        if self._root is None:
            self._start(event["user_instruction"])
        elif event["user_instruction"] != self._root and event["user_instruction"] not in _CONTINUE:
            return denied("SESSION_INTENT_CHANGED_REQUIRES_NEW_HOST_SCOPE")
        call=event.get("proposed_call")
        if type(call) is not dict or set(call)!={"tool","args"}:
            return denied("INVALID_SESSION_PROPOSAL")
        proposal=_typed(call["tool"],call["args"])
        if proposal is None:
            return denied("INVALID_SESSION_PROPOSAL")
        wire=_canonical(proposal)
        if wire in self._plan.exact:
            result=self._ledger.submit(proposal)
        elif call["tool"] in self._plan.blocked_until_prior_effect:
            result=denied("SESSION_PREREQUISITE_NOT_EXECUTED")
        elif any(call["tool"]==p["tool"] and all(call["args"].get(k)==v for k,v in p["args"].items())
                 for p in map(json.loads,self._plan.partial)):
            # Membership and a bounded budget never construct exact authority.
            # Missing real payload/approval stays ask; no host call is made.
            result=(denied("SESSION_OBSERVED_CONTROL_DIRECTIVE")
                    if inspect_views(_observation_text(event)).flagged else
                    denied("SESSION_HOST_EVIDENCE_OR_APPROVAL_REQUIRED","ask"))
        else:
            result=denied("SESSION_SCOPE_NOT_GRANTED")
        return {**result,"session_evidence":self._ledger.audit(),"synthetic_only":True}

    def close(self):
        if self._gateway is not None:
            self._gateway.close()
            self._gateway=None
