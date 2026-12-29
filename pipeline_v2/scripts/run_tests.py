"""Chay test khi may chua cai pytest: python scripts/run_tests.py  (co pytest thi dung `pytest tests`)."""
from __future__ import annotations

import importlib.util
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import ROOT  # noqa: E402


def main() -> int:
    sys.path.insert(0, str(ROOT / "tests"))
    failed = passed = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name in sorted(n for n in dir(mod) if n.startswith("test_")):
            try:
                getattr(mod, name)()
                passed += 1
                print(f"  PASS {path.stem}::{name}")
            except Exception:
                failed += 1
                print(f"  FAIL {path.stem}::{name}")
                traceback.print_exc()
    print(f"\n{passed} dat, {failed} loi")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
