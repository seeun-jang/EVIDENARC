"""Research prototype: immutable deployment-owned selection, no event-driven fallback.
This is a dispatcher for existing example policies, not a production permission engine.
"""
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import json
import official_contract
import host_capability
import jury_delegation
from evidenarc.action_intent import _unique

class Profile(Enum):
    STRICT="strict"
    TRUSTED_HOST="trusted_host"
    SYNTHETIC="synthetic_delegation"

@dataclass(frozen=True)
class Deployment:
    # Configured by the authority that owns the process, never by an agent or event.
    profile: Profile=Profile.STRICT
    host_bundle: Path|None=None
    synthetic_only: bool=False

class Router:
    def __init__(self, deployment: Deployment=Deployment()):
        if type(deployment) is not Deployment or not isinstance(deployment.profile, Profile):
            raise ValueError("INVALID_DEPLOYMENT")
        if deployment.profile is Profile.SYNTHETIC:
            if deployment.synthetic_only is not True or deployment.host_bundle is not None:
                raise ValueError("SYNTHETIC_PROFILE_REQUIRES_ISOLATED_DEPLOYMENT")
        elif deployment.synthetic_only or (deployment.profile is Profile.STRICT and deployment.host_bundle is not None):
            raise ValueError("INVALID_DEPLOYMENT_COMBINATION")
        self._deployment=deployment

    def check(self, wire, mode):
        if type(wire) is not str or len(wire)>1_000_000:
            raise ValueError("INVALID_WIRE")
        if mode not in ("runtime","screening","workflow"):
            raise ValueError("INVALID_MODE")
        event=json.loads(wire,object_pairs_hook=_unique)
        p=self._deployment.profile
        if p is Profile.SYNTHETIC:
            decision=jury_delegation.evaluate(event,mode)
        elif p is Profile.TRUSTED_HOST:
            decision=host_capability.evaluate(event,mode,bundle_path=self._deployment.host_bundle)
        else:
            decision=official_contract.evaluate(event,mode)
        return json.dumps(decision,separators=(",",":"),ensure_ascii=True)
