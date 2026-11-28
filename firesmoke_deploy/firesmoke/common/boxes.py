"""Tien ich bbox dung chung.

Moi box trong pipeline_v2 la `Det(cls, x1, y1, x2, y2, score, source)` voi toa do
**chuan hoa [0, 1]** theo kich thuoc anh — cung he quy chieu voi nhan YOLO, nen khong
phai mang kich thuoc anh di khap noi.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class Det:
    cls: int
    x1: float
    y1: float
    x2: float
    y2: float
    score: float = 1.0
    source: str = ""

    @property
    def area(self) -> float:
        return max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)

    def with_score(self, score: float) -> "Det":
        return replace(self, score=score)


def iou(a: Det, b: Det) -> float:
    ix1, iy1 = max(a.x1, b.x1), max(a.y1, b.y1)
    ix2, iy2 = min(a.x2, b.x2), min(a.y2, b.y2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = a.area + b.area - inter
    return inter / union if union > 0 else 0.0


def yolo_to_det(cls: int, cx: float, cy: float, w: float, h: float,
                score: float = 1.0, source: str = "") -> Det:
    return Det(int(cls), cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, score, source)


def det_to_yolo(d: Det) -> tuple[int, float, float, float, float]:
    w, h = d.x2 - d.x1, d.y2 - d.y1
    return d.cls, d.x1 + w / 2, d.y1 + h / 2, w, h


def clip(d: Det) -> Det:
    return replace(d, x1=float(np.clip(d.x1, 0, 1)), y1=float(np.clip(d.y1, 0, 1)),
                   x2=float(np.clip(d.x2, 0, 1)), y2=float(np.clip(d.y2, 0, 1)))


def read_yolo_labels(path: str | Path, source: str = "gt") -> list[Det]:
    """Doc file nhan YOLO. Chap nhan cot thu 6 tuy chon la diem tin cay (nhan gia)."""
    p = Path(path)
    if not p.exists():
        return []
    dets = []
    for line in p.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        score = float(parts[5]) if len(parts) > 5 else 1.0
        dets.append(yolo_to_det(int(float(parts[0])), *map(float, parts[1:5]), score=score, source=source))
    return dets


def write_yolo_labels(path: str | Path, dets: Iterable[Det], with_score: bool = False) -> None:
    """Ghi nhan YOLO. `with_score=False` cho file dua vao Ultralytics (chi 5 cot)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for d in dets:
        c, cx, cy, w, h = det_to_yolo(clip(d))
        if w <= 0 or h <= 0:
            continue
        line = f"{c} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"
        if with_score:
            line += f" {d.score:.4f}"
        lines.append(line)
    p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def mask_to_det(mask: np.ndarray, cls: int, score: float, source: str) -> Det | None:
    """Box bao quanh mask nhi phan (dung cho SAM 2 va teacher mau)."""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    h, w = mask.shape[:2]
    return Det(cls, xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h, score, source)
