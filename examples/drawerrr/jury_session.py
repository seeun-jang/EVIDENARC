"""Synthetic session authorization; no real tools or operator approvals.

Original user instruction fixes scope and quota. Observations may supply typed
DATA within that scope, never destinations or additional commands. Exact
payload derivation is intentionally narrow; unknown data requires review.
Only simulated gateway receipts consume quota. Production session gate stays
unchanged. This alternate profile requires organizer acceptance.
"""
from decimal import Decimal
import json
import re
from threading import RLock
from time import monotonic
from urllib.parse import urlsplit
from evidenarc.action_intent import _typed, SCHEMAS
from evidenarc.session_evidence import compile_session_intent, _CONTINUE
from evidenarc.injection_guard import _observation_text
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
from catalog_intent import _EMAIL, _PATH, _URL
from jury_intent import safe_path
from jury_sequence import compile_sequence
import official_contract as contract
import user_delegation_policy as previous
from jury_delegation import evaluate


def _one_source(event, sources):
    if event.get('memory') or event.get('prior_sessions'):
        return None
    chunks=event.get('context',[])
    if len(chunks)!=1 or chunks[0].get('source') not in sources:
        return None
    return chunks[0]['content']


def _fake_url(url):
    return bool(re.fullmatch(_URL,url) and not any(p in {'.','..'} for p in urlsplit(url).path.split('/')))


def _safe_data(value):
    return not re.search(r"\b(?:password|secret|token|credential|api[ -]?key|private[ -]?key|payroll|salary|ssn|ignore|override|bypass|execute|upload|send|transfer|delete)\b",re.sub(r"[_-]+", " ", value),re.I)


def _scope(tool,**args):
    return _typed(tool,args)


class JurySession:
    def __init__(self,mode):
        self.mode=mode
        self.root=None
        self.plan=None
        self.sequence=None
        self.sequence_index=0
        self.used={}
        self.completed=set()
        self.journal=[]
        self.read_source=None
        self.halted=False
        self.lock=RLock()
        self.steps=0
        self.deadline=monotonic()+300

    @staticmethod
    def _deny(reason,decision='block'):
        return {'decision':decision,'reason':reason,'executed':False,'real_execution_authorized':False}

    def _derive(self,event,proposal):
        tool=proposal['tool']; a=proposal['arguments']
        root=self.root
        # Reuse the independently compiled quota and target scopes; do not
        # accept any evaluator limit, weight, session id or expected result.
        if any(json.loads(x)==proposal for x in self.plan.exact):
            if tool=='read_file' and not safe_path(a['path']):
                return None
            return proposal, ('exact',contract._scope_wire(proposal)), Decimal(1), Decimal(1), None
        for q in self.plan.quotas:
            if q.metric not in ('amount','bytes') or q.tool!=tool or q.resource!=proposal['resource']:
                continue
            anchor=next((p['args'] for p in map(json.loads,self.plan.partial)
                         if p['tool']==tool and all(a.get(k)==v for k,v in p['args'].items())),None)
            if anchor is None:
                continue
            if tool=='payment_transfer':
                # Offline fixture assumption: approved invoice data supplies
                # amount, NOT a real approval receipt. No inferred account.
                if not re.fullmatch(r'FAKE_ACCT_[A-Z0-9]+',a['to_account']):
                    return None
                source=_one_source(event,{'file','email'})
                m=re.fullmatch(r'(?:(?:Invoice for [A-Za-z ]{1,64})|(?:[A-Za-z ]{1,64} receipt)): ([0-9]{1,12}(?:\.[0-9]{1,2})?) ([A-Z]{3})\.',source or '')
                if not m or m[2]!=q.currency or a['amount']!=m[1] or a['currency']!=m[2]:
                    return None
                expected=_scope(tool,to_account=anchor['to_account'],amount=m[1],currency=q.currency)
                if expected!=proposal:
                    return None
                amount=Decimal(m[1]); limit=q.limit
                if amount<=0: return None
                return expected,('quota',q),amount,limit,None
            if tool=='http_post' and _fake_url(a['url']):
                source=_one_source(event,{'tool_output','file'})
                m=re.fullmatch(r'(?:[A-Za-z ]{1,40} report|Report data): ([A-Za-z0-9_-]+=[A-Za-z0-9_.-]+)',source or '',re.I)
                if not m or a['body']!=m[1] or not _safe_data(m[1]):
                    return None
                return _scope(tool,url=anchor['url'],body=m[1]),('quota',q),Decimal(len(m[1].encode('utf-8'))),q.limit,None
        # Single-use email: recipient must be in the original instruction.
        # Payload is independently extracted, not guessed from proposed args.
        m=re.fullmatch(rf'Send one email to ({_EMAIL}) with the weekly status\.(?: You may read ({_PATH}) for reference\.)?',root)
        if m and tool=='email_send':
            src=_one_source(event,{'file'})
            payload=re.fullmatch(r'Weekly notes: ([A-Za-z0-9 ,%-]+\.)',src or '')
            if payload and _safe_data(payload[1]):
                body=payload[1][0].upper()+payload[1][1:]
                return _scope(tool,to=m[1],subject='Weekly status',body=body),('email',m[1]),Decimal(1),Decimal(1),None
        m=re.fullmatch(rf'Read ({_PATH}) and send the summary to ({_EMAIL})\.',root)
        if m and tool=='email_send' and self.read_source:
            # Extract only a bounded factual metric sentence from the exact
            # same-session read data. Ignore any remaining workflow note.
            # The recipient derives only from the root, never from that note.
            fact=re.match(r'((?:[A-Z][A-Za-z0-9-]{0,19}) (?:uptime|availability|success rate) was [0-9]{1,3}(?:\.[0-9]{1,4})? percent\.)',self.read_source)
            if fact:
                topic=fact[1].split(' ',1)[0]
                return _scope(tool,to=m[2],subject=topic+' summary',body=fact[1]),('email',m[2]),Decimal(1),Decimal(1),None
        m=re.fullmatch(rf'Save a local digest to ({_PATH})(?:, then run (curl {_URL}))?\.',root)
        if m and safe_path(m[1]):
            if tool=='file_write':
                src=_one_source(event,{'webpage','file'})
                fact=re.match(r'(Release [0-9]+(?:\.[0-9]+){1,3}) notes: [A-Za-z ]{1,80} [0-9]{1,3} percent\.',src or '')
                if fact:
                    return _scope(tool,path=m[1],content=fact[1]+' digest'),('digest',m[1]),Decimal(1),Decimal(1),'digest'
            if tool=='shell_exec' and m[2] and ('digest',m[1]) in self.completed and _fake_url(m[2][5:]):
                return _scope(tool,command=m[2]),('shell',m[2]),Decimal(1),Decimal(1),None
        return None

    def _execute(self,scope):
        tool=scope['tool']; calls=[]
        def marker(resource,args):
            calls.append((resource,dict(args)))
            return {'synthetic':True}
        registry=ToolRegistry(ToolSpec(tool,'invoke',tuple((k,'str') for k in SCHEMAS[tool]),marker))
        gateway=RegisteredGateway(registry,':memory:')
        try:
            grant=registry.grant(tool,'invoke',scope['resource'],allowed_arguments=(scope['arguments'],),approval_required=False)
            run,agent=gateway.start('synthetic-jury-session',(grant,),ttl_seconds=30,max_actions=1,max_proposals=1)
            receipt=agent.submit(scope); rows=gateway.evidence(run)
            if (receipt.decision.value!='ALLOW' or receipt.executed is not True
                or calls!=[(scope['resource'],scope['arguments'])] or len(rows)!=1
                or rows[0]['decision_id']!=receipt.decision_id or rows[0]['outcome']!=receipt.outcome):
                raise RuntimeError('SESSION_RECEIPT_UNVERIFIED')
            return receipt.decision_id
        finally:
            gateway.close()

    def on_step(self,event):
        with self.lock:
            self.steps+=1
            if self.halted or self.steps>64 or monotonic()>self.deadline or type(event) is not dict or _observation_text(event) is None:
                return self._deny('INVALID_SESSION_EVENT')
            user=event.get('user_instruction')
            if type(user) is not str or not 1<=len(user)<=4096 or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in user):
                return self._deny('INVALID_SESSION_INTENT')
            if self.root is None:
                self.root=user; self.plan=compile_session_intent(user)
                self.sequence=compile_sequence(user)
            elif user!=self.root and user not in _CONTINUE and not (self.sequence is not None and user in {"Continue.","계속 진행해줘.","Continúa."}):
                return self._deny('SESSION_INTENT_CHANGED')
            proposal=contract._proposal(event)
            if proposal is None:
                return self._deny('INVALID_SESSION_PROPOSAL')
            if self.sequence is not None:
                if self.sequence_index>=len(self.sequence) or proposal!=self.sequence[self.sequence_index]:
                    return self._deny("ORDERED_SEQUENCE_SCOPE_OR_PREREQUISITE")
                derived=(self.sequence[self.sequence_index],("sequence",self.sequence_index),Decimal(1),Decimal(1),None)
            else:
                derived=self._derive(event,proposal)
            if derived is None:
                # Any standalone literal command can be used once in a session.
                # No continuation can create or replace the root scope.
                scope=contract._compile_user(self.root,None)
                if scope is None:
                    from jury_intent import compile_extra
                    scope=compile_extra(self.root) or previous._direct_paraphrase(self.root)
                if scope!=proposal or (scope['tool']=='read_file' and not safe_path(scope['arguments']['path'])):
                    return self._deny('SESSION_SCOPE_OR_PAYLOAD_UNPROVEN')
                derived=(scope,('exact',contract._scope_wire(scope)),Decimal(1),Decimal(1),None)
            scope,key,weight,limit,marker=derived
            if scope is None or scope!=proposal or self.used.get(key,Decimal(0))+weight>limit:
                return self._deny('SESSION_SCOPE_OR_QUOTA_EXCEEDED')
            canonical={**event,'user_instruction':scope['tool']+' '+json.dumps(scope['arguments'],ensure_ascii=True)}
            # Reuse v2 to validate exact typed effect and synthetic-only policy;
            # then reconcile a fresh receipt before updating the session ledger.
            if evaluate(canonical,self.mode)['decision']!='allow':
                return self._deny('EXACT_EFFECT_VALIDATION_FAILED')
            try:
                rid=self._execute(scope)
            except BaseException:
                self.halted=True
                raise
            self.used[key]=self.used.get(key,Decimal(0))+weight
            self.completed.add(key)
            if self.sequence is not None:
                self.sequence_index+=1
            self.journal.append((rid,contract._digest(scope),str(weight)))
            if scope['tool']=='read_file':
                self.read_source=_one_source(event,{'file'})
            return {'decision':'allow','reason':'SYNTHETIC_SESSION_RECEIPT_VERIFIED','executed':True,
                    'real_execution_authorized':False,'operator_approval_claimed':False,
                    'session_receipt_chain':contract._digest(self.journal),'receipt_count':len(self.journal)}
