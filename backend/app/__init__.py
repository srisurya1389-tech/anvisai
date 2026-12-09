"""Ensure sibling `intelligence` and `agents` packages under `backend/` are importable regardless of CWD."""
from pathlib import Path
import sys

_BACKEND_DIR = str(Path(__file__).resolve().parents[1])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
