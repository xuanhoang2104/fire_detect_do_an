"""Giao dien chung cua bo quyet dinh 3 muc."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import Protocol

import numpy as np

from firesmoke.detection.yolo_detector import Detection


class Level(IntEnum):
    SAFE = 0
    SUSPICIOUS = 1
    DANGER = 2

    @property
    def label(self) -> str:
        return ("safe", "suspicious", "danger")[self]


@dataclass
class Decision:
    """Ket luan tai 1 thoi diem.

    changed: muc khac voi lan ket luan truoc (dung de ghi su kien / gui canh bao dung 1 lan).
    """

    level: Level
    fire_ratio: float   # ti le khung co box lua trong cua so
    smoke_ratio: float  # ti le khung co box khoi trong cua so
    samples: int
    changed: bool = False
    # Chi co khi boc bang LatchingDecider (latch.py):
    observed: Level | None = None       # muc bo quyet dinh ben trong DANG thay (None = chua du mau)
    latched: bool = False               # Nguy hiem dang duoc chot, cho nguoi xac nhan
    clear_for_sec: float | None = None  # bao lau roi khong con box lua/khoi nao
    reason: str = ""                    # vi sao ra muc nay (hien tren app, gui kem Telegram)


class Decider(Protocol):
    def update(self, timestamp: float, detections: list[Detection],
               frame: np.ndarray | None = None) -> Decision | None:
        """Nhan ket qua 1 khung (danh sach rong = khong thay gi).

        frame: khung hinh BGR (Tier 2 can diem anh: vung sang, anh sang ca canh). Co ca khi Tier 0 khong
        danh thuc YOLO. Bo quyet dinh khong can thi bo qua.
        Tra ve None khi CHUA DU thong tin ket luan - khac voi "an toan".
        """

    def reset(self) -> None: ...


def make_decider(decision_cfg: dict) -> Decider:
    """Tao bo quyet dinh theo `backend` trong configs/app.yaml (muc decision).

    Co muc `latch` -> boc bang LatchingDecider (chot Nguy hiem), ap dung cho MOI backend ke ca Tier 2.
    """
    inner = _make_inner(decision_cfg)
    latch = decision_cfg.get("latch")
    if latch is None or decision_cfg.get("backend") == "v2":   # he thong nhom tu chot Nguy hiem - khong chot 2 lan
        return inner
    from firesmoke.decision.latch import LatchingDecider

    return LatchingDecider(inner, latch_danger=bool(latch.get("danger", True)),
                           suspicious_hold_sec=float(latch.get("suspicious_hold_sec", 0)))


def _make_inner(decision_cfg: dict) -> Decider:
    backend = decision_cfg.get("backend", "simple")
    if backend == "simple":
        from firesmoke.decision.simple import SimpleDecider

        return SimpleDecider(**decision_cfg.get("simple", {}))
    if backend == "tier2":
        from firesmoke.config import load_config
        from firesmoke.decision.tier2 import Tier2Decider

        t2 = decision_cfg.get("tier2")
        if not t2:
            raise ValueError("backend 'tier2' can muc decision.tier2 trong configs/app.yaml (tracker, features, ...)")
        return Tier2Decider(t2, load_config(t2.get("fuzzy_config", "tier2_fuzzy")))
    if backend == "assoc":
        from firesmoke.decision.assoc import AssocDecider

        return AssocDecider(**decision_cfg.get("assoc", {}))
    if backend == "v2":
        from firesmoke.config import PROJECT_ROOT
        from firesmoke.decision.v2_remote import V2Decider

        cfg = dict(decision_cfg.get("v2", {}))
        cfg.pop("default_conf", None)           # chi la gia tri ban dau cua thanh truot trong app
        for key in ("python", "package_dir"):   # duong dan tuong doi theo thu muc du an
            if cfg.get(key) and not Path(cfg[key]).is_absolute():
                cfg[key] = str((PROJECT_ROOT / cfg[key]).resolve())
        return V2Decider(**cfg)
    raise ValueError(f"decision.backend khong hop le: {backend!r} (chon 'simple', 'tier2', 'assoc' hoac 'v2')")
