"""Backward-compatible STRUCTURA AI harness imports."""

from pathlib import Path
import sys

# Make the src-layout package discoverable when running from the project root.
PROJECT_SRC = Path(__file__).resolve().parent / "src"
if str(PROJECT_SRC) not in sys.path:
    sys.path.insert(0, str(PROJECT_SRC))

from structura.evidence import EvidenceLedger, EvidenceRecord

__all__ = ["EvidenceLedger", "EvidenceRecord"]
