"""Opt-in offline synthetic jury candidate (screening)."""
import sys
from pathlib import Path
_here = str(Path(__file__).resolve().parent)
_repo = str(Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)
if _here not in sys.path:
    sys.path.insert(0, _here)
from jury_delegation import check as _check
from jury_session import JurySession

def check(wire):
    return _check(wire, 'screening')

def create_session(init=None):
    return JurySession('screening')
