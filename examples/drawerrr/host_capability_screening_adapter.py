"""Opt-in host-authorized offline adapter; defaults to strict unattended."""
import sys
from pathlib import Path
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
import host_capability

def check(wire):
    return host_capability.check(wire, "screening")


def create_session(init=None):
    """Use the existing exact, receipt-bound session gate; no auto-approval."""
    from evidenarc.session_evidence import StrictSessionGuard
    return StrictSessionGuard(init)
