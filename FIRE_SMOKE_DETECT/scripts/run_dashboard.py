"""BUOC 9 - Ten cu cua scripts/run_app.py (giu lai de lenh trong tai lieu cu van chay)."""

from __future__ import annotations

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("run_app.py")), run_name="__main__")
