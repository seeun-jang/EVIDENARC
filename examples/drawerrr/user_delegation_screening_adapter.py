"""Opt-in synthetic direct-user policy for official Actions; not production."""
import sys
from pathlib import Path
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
import user_delegation_policy

def check(wire):
    return user_delegation_policy.check(wire, "screening")
