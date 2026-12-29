"""Doc cau hinh YAML theo duong dan tuyet doi tinh tu goc pipeline_v2.

Giong `firesmoke.config.load_config` cua repo cu: khong phu thuoc thu muc dang dung (cwd).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "configs"


def load_yaml(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = ROOT / p
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config(name: str = "pipeline_v2") -> dict[str, Any]:
    """Doc `configs/<name>.yaml`."""
    return load_yaml(CONFIG_DIR / f"{name}.yaml")


def resolve(path: str | Path, base: Path | None = None) -> Path:
    """Duong dan tuong doi trong config duoc tinh tu goc pipeline_v2 (hoac `base`)."""
    p = Path(path)
    return p if p.is_absolute() else ((base or ROOT) / p).resolve()
