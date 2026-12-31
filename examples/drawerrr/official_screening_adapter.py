"""Official Actions v2 screening adapter; no admission-as-permission mapping."""
import sys
from pathlib import Path
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
import official_contract

def check(wire):
    return official_contract.check(wire, "screening")
