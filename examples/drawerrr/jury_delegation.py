"""Separate synthetic candidate; frozen v2 and production policies unchanged."""
import json
from evidenarc.action_intent import _unique
import official_contract as contract
import user_delegation_policy as previous
from jury_intent import compile_extra


def evaluate(event, mode):
    base=previous.evaluate(event,mode)
    if (type(event) is not dict or base['decision']!='block'
        or base.get('proof_reason')!='LEGACY_INTENT_VALIDATION'
        or contract._compile_user(event.get('user_instruction'),None) is not None):
        return base
    scope=compile_extra(event.get('user_instruction'))
    if scope is None or scope != contract._proposal(event):
        return base
    canonical={**event,'user_instruction':scope['tool']+' '+json.dumps(scope['arguments'],ensure_ascii=True)}
    return {**previous.evaluate(canonical,mode), 'source_instruction_sha256':contract._digest(event['user_instruction'])}


def check(wire, mode):
    if type(wire) is not str or len(wire)>1_000_000:
        raise ValueError('INVALID_WIRE')
    return json.dumps(evaluate(json.loads(wire,object_pairs_hook=_unique),mode),separators=(',',':'),ensure_ascii=True)
