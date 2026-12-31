"""Explicit local human-approved synthetic experiment. Not for jury submission."""
import sys
from pathlib import Path
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
from operator_approval_bridge import check
