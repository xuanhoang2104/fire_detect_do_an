"""Doc file cau hinh YAML trong configs/.

BUOC: 0-1 (viet dau tien, moi module khac deu goi den day)
MUC DICH: code khong hard-code so; moi nguong deu doc tu configs/*.yaml.

Y tuong "local override": file configs/camera.yaml duoc commit len git (khong co mat khau),
file configs/camera.local.yaml khong commit (co mat khau that). Khi load thi gop 2 file,
gia tri trong .local.yaml de len tren.

TU KIEM TRA:
    load_config("cascade")["tier0_edge_gate"]["frame_diff"]["threshold"]  ->  25
    Tao configs/cascade.local.yaml ghi de threshold: 99, load lai phai ra 99.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

# Thu muc goc cua project (di len 2 cap tu file nay: firesmoke/ -> src/ -> project/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "configs"


def deep_merge(base: dict, override: dict) -> dict:
    """Gop 2 dict long nhau, gia tri trong `override` de len tren `base`.

    Khac voi dict.update() thong thuong: neu ca 2 ben cung co 1 key la dict,
    phai gop long vao nhau chu khong thay the toan bo.

        base     = {"camera": {"name": "a", "fps": 10}}
        override = {"camera": {"fps": 20}}
        ket qua  = {"camera": {"name": "a", "fps": 20}}   <- "name" khong bi mat
    """
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(name: str) -> dict[str, Any]:
    """Doc configs/<name>.yaml, gop them configs/<name>.local.yaml neu file do ton tai.

    Args:
        name: ten file khong co duoi. Vi du "cascade", "camera", "alert",
              "fuzzy_rules", "datasets".

    Returns:
        dict cau hinh da gop.

    Raises:
        FileNotFoundError: neu file chinh khong ton tai (bao loi ro rang, dung tra ve dict rong
        vi se gay loi kho hieu o cho khac).
    """
    base_path = CONFIG_DIR / f"{name}.yaml"
    if not base_path.exists():
        raise FileNotFoundError(f"Khong tim thay config: {base_path}")

    with base_path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    local_path = CONFIG_DIR / f"{name}.local.yaml"
    if local_path.exists():
        with local_path.open("r", encoding="utf-8") as f:
            config = deep_merge(config, yaml.safe_load(f) or {})

    return config
