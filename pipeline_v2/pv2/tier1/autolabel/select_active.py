"""Chon khung cho nguoi duyet (active learning) va nhap lai ket qua da sua.

Nguoi duyet chi sua box co san (nhanh hon ve tu dau nhieu lan). Uu tien khung ma may "khong
chac": teacher bat dong, diem gop lung chung quanh 0,5, khung IR, va khung thuoc video `pos`
ma khong con box nao (nhieu kha nang bo sot lua that).

Xuat ra cau truc YOLO chuan (`images/`, `labels/`, `classes.txt`) — CVAT ("YOLO 1.1") va
Label Studio deu nhap duoc.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from ...common.boxes import Det, iou, read_yolo_labels, write_yolo_labels
from ...data.manifest import FrameRecord


@dataclass
class Candidate:
    record: FrameRecord
    fused: list[Det]
    priority: float


def disagreement(per_teacher: Sequence[Sequence[Det]], iou_thr: float = 0.3) -> float:
    """Ti le box cua moi teacher khong co box cung lop o teacher khac (0 = dong thuan hoan toan)."""
    if len(per_teacher) < 2:
        return 0.0
    total, unmatched = 0, 0
    for a_idx, a in enumerate(per_teacher):
        others = [d for b_idx, b in enumerate(per_teacher) if b_idx != a_idx for d in b]
        for d in a:
            total += 1
            if not any(o.cls == d.cls and iou(o, d) >= iou_thr for o in others):
                unmatched += 1
    return unmatched / total if total else 0.0


def priority(record: FrameRecord, per_teacher: Sequence[Sequence[Det]], fused: Sequence[Det]) -> float:
    p = disagreement(per_teacher)
    if fused:
        p += max(1.0 - abs(2 * d.score - 1.0) for d in fused)  # 1.0 khi diem = 0.5
    elif record.video_label == "pos":
        p += 1.0  # video co lua ma khung trang -> co the bo sot
    if record.is_ir:
        p += 0.5  # du lieu IR co nhan that la thu dang thieu nhat (docs/04)
    return p


def export_for_review(candidates: Sequence[Candidate], out_dir: str | Path, top_n: int = 400,
                      class_names: Sequence[str] = ("fire", "smoke")) -> list[Candidate]:
    out = Path(out_dir)
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "labels").mkdir(parents=True, exist_ok=True)
    (out / "classes.txt").write_text("\n".join(class_names) + "\n", encoding="utf-8")
    chosen = sorted(candidates, key=lambda c: c.priority, reverse=True)[:top_n]
    lines = ["frame_path,video_id,video_label,is_ir,priority"]
    for c in chosen:
        src = Path(c.record.frame_path)
        shutil.copyfile(src, out / "images" / src.name)
        write_yolo_labels(out / "labels" / f"{src.stem}.txt", c.fused)
        lines.append(f"{src},{c.record.video_id},{c.record.video_label},{c.record.is_ir},{c.priority:.3f}")
    (out / "review_list.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return chosen


def import_reviewed(review_dir: str | Path) -> dict[str, list[Det]]:
    """Doc nhan da sua: {ten anh (stem): box}. Box da duyet co diem 1.0, nguon 'human'."""
    lbl_dir = Path(review_dir) / "labels"
    return {p.stem: read_yolo_labels(p, source="human") for p in sorted(lbl_dir.glob("*.txt"))}
