"""Dung chung cho cac script CLI: ep UTF-8 cho console, doc config, duong dan tuyet doi.

Moi script trong scripts/<tang>/ tu them goc pipeline_v2 vao sys.path roi `from pv2.cli import ...`.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Console Windows mac dinh cp1252 (su co 15/09/2026 o docs/04) -> ep UTF-8 de in duoc tieng Viet
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from .config import load_config, load_yaml, resolve  # noqa: E402


def get_config(path: str | None):
    """`--config` co the la ten trong configs/ hoac duong dan file YAML."""
    if path is None:
        return load_config("pipeline_v2")
    p = Path(path)
    return load_yaml(p) if p.suffix in {".yaml", ".yml"} else load_config(path)


def P(cfg: dict, key: str) -> Path:
    """Duong dan tuyet doi cua `cfg['paths'][key]`."""
    return resolve(cfg["paths"][key])
