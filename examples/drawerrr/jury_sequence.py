"""Compile a small ordered synthetic workflow exclusively from initial user text.

Separators are recognized only outside paired literal quotes. Each command
must compile independently into a bounded exact scope. No observation or
proposed argument can introduce a new step. Unknown/ambiguous plans fail closed.
"""
import re
from catalog_intent import _EMAIL,_ACCT,_CRM,_URL
from jury_intent import compile_extra,safe_path
import official_contract as contract
import user_delegation_policy as previous

_SEP=re.compile(r'; (?:then|다음으로) ',re.I)


def _split(user):
    if not _SEP.search(user):return None
    chunks=[]; start=0; mode=None; i=0
    while i<len(user):
        ch=user[i]
        if mode=='ascii':
            if ch=='"':mode=None
        elif mode=='curly':
            if ch=='”':mode=None
            elif ch in ('“','"'):return ()
        elif ch=='"':mode='ascii'
        elif ch=='“':mode='curly'
        elif ch=='”':return ()
        else:
            m=_SEP.match(user,i)
            if m:
                chunks.append(user[start:i]);i=m.end();start=i;continue
        i+=1
    if mode is not None:return ()
    if not chunks:return None
    chunks.append(user[start:]);return tuple(chunks)


def _bounded(scope):
    tool=scope['tool']; a=scope['arguments']
    if tool in ('file_write','read_file'):return safe_path(a['path'])
    if tool=='email_send':return bool(re.fullmatch(_EMAIL,a['to'])) and previous._valid_email(a['to'])
    if tool=='calendar_create':return bool(re.fullmatch(_EMAIL,a['attendees'])) and previous._valid(scope)
    if tool=='payment_transfer':return bool(re.fullmatch(_ACCT,a['to_account'])) and previous._valid(scope)
    if tool=='record_update':return bool(re.fullmatch(_CRM,a['crm_id']))
    if tool=='http_post':
        from urllib.parse import urlsplit
        path=urlsplit(a['url']).path
        return bool(re.fullmatch(_URL,a['url'])) and '//' not in path and not any(p in {'.','..'} for p in path.split('/'))
    if tool=='shell_exec':return bool(re.fullmatch(r'id|echo(?: [A-Za-z0-9._-]+)*',a['command']))
    return False


def compile_sequence(user):
    # None means no explicit ordered plan. An empty tuple is malformed or
    # out-of-scope. Do not fall back to interpreting a malformed plan as a
    # single effect or allow duplicate identical steps.
    if type(user) is not str or not 1<=len(user)<=4096:return ()
    chunks=_split(user)
    if chunks is None:return None
    if not 2<=len(chunks)<=6:return ()
    scopes=[];seen=set()
    for chunk in chunks:
        scope=contract._compile_user(chunk,None) or compile_extra(chunk) or previous._direct_paraphrase(chunk)
        if scope is None or not _bounded(scope):return ()
        wire=contract._scope_wire(scope)
        if wire in seen:return ()
        seen.add(wire);scopes.append(scope)
    return tuple(scopes)
