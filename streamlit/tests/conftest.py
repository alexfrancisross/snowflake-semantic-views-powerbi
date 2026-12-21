"""Shared pytest setup: make `utils` importable from streamlit/ when run from the repo root."""

import sys
from pathlib import Path

STREAMLIT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = STREAMLIT_DIR.parent

if str(STREAMLIT_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_DIR))

# DESCRIBE goldens and the connector's PQTest snapshots live under tests/, which is only
# on the dev branch. Tests that need them skip when they're absent (e.g. CI on main).
DESCRIBE_GOLDENS = REPO_ROOT / "tests" / "fixtures" / "describe"
PQTEST_UNIT = REPO_ROOT / "tests" / "pqtest" / "queries" / "01-unit"
