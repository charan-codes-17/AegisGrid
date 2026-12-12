"""Make the ``simulation`` package importable when running ``pytest`` from the
repository root (the scripts use plain module imports such as ``import config``).
"""
from __future__ import annotations

import sys
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent.parent / "simulation"
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))
