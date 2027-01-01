"""Unattended experimental v3; capability may not originate from the wire."""
import sys
from pathlib import Path
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
import risk_delegation
def check(wire):
    return risk_delegation.check(wire, "screening")
