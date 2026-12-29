"""Chay test khong can pytest (tu thu muc goc goi):  python tests/run_tests.py [ten_file ...]
Co pytest thi dung:  python -m pytest tests"""
from __future__ import annotations

import importlib.util
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def main() -> int:
    only = set(sys.argv[1:])
    failed = passed = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        if only and path.stem not in only:
            continue
        spec = importlib.util.spec_from_file_location(path.stem, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name in sorted(n for n in dir(mod) if n.startswith("test_")):
            try:
                getattr(mod, name)()
                passed += 1
                print(f"  DAT {path.stem}::{name}", flush=True)
            except Exception:
                failed += 1
                print(f"  LOI {path.stem}::{name}", flush=True)
                traceback.print_exc()
    print(f"\n{passed} dat, {failed} loi")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
