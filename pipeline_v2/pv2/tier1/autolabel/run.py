"""Dieu phoi giai doan B: teacher -> (SAM 2) -> WBF -> nhan yeu muc video -> tap nhan gia.

Ket qua cho moi khung: list[Det] (co the rong = anh nen) hoac None (loai khoi tap YOLO).
"""
from __future__ import annotations

import shutil
from collections import defaultdict
from pathlib import Path
from typing import Sequence

from ...common.boxes import Det, write_yolo_labels
from ...data.manifest import FrameRecord, yolo_policy
from .fuse import apply_video_label, fill_gaps, weighted_boxes_fusion
from .select_active import Candidate, priority


def group_by_video(records: Sequence[FrameRecord]) -> dict[str, list[FrameRecord]]:
    groups: dict[str, list[FrameRecord]] = defaultdict(list)
    for r in records:
        groups[r.video_id].append(r)
    for v in groups.values():
        v.sort(key=lambda r: r.t_sec)
    return dict(groups)


def autolabel(records: Sequence[FrameRecord], teachers: Sequence, *, weights: Sequence[float] | None = None,
              sam2=None, wbf_iou: float = 0.55, label_cfg: dict | None = None,
              reviewed: dict[str, list[Det]] | None = None
              ) -> tuple[dict[str, list[Det] | None], list[Candidate]]:
    """Tra ve (nhan cuoi theo frame_path, danh sach ung vien de nguoi duyet)."""
    label_cfg = label_cfg or {}
    reviewed = reviewed or {}
    skip = set(label_cfg.get("exclude_sources", ()))
    final: dict[str, list[Det] | None] = {}
    candidates: list[Candidate] = []
    for vid, recs in group_by_video(records).items():
        policy = yolo_policy(recs[0].video_label)
        if policy == "exclude" or recs[0].source in skip:
            for r in recs:
                final[r.frame_path] = None
            continue
        paths = [r.frame_path for r in recs]
        if policy == "background":
            # Khong can chay teacher: video khong co khoi/lua vat ly -> chac chan la nen.
            for r in recs:
                final[r.frame_path] = []
            continue

        per_teacher = [t.predict(paths) for t in teachers]          # [teacher][frame] -> dets
        per_frame = [[per_teacher[m][i] for m in range(len(teachers))] for i in range(len(recs))]
        fused = [weighted_boxes_fusion(pf, weights, iou_thr=wbf_iou) for pf in per_frame]
        if sam2 is not None and len(recs) > 1:
            # SAM 2 chi LAP CHO TRONG: khong dua vao WBF vi WBF chia diem theo so teacher dong y,
            # ma box lan truyen ton tai dung o khung teacher bo sot -> se luon bi chia nho roi loai.
            propagated = sam2.propagate(paths, fused)
            fused = [fill_gaps(f, p) for f, p in zip(fused, propagated)]
        constrained = apply_video_label(
            fused, recs[0].video_label,
            pos_min_score=label_cfg.get("pos_min_score", 0.35),
            unknown_min_score=label_cfg.get("unknown_min_score", 0.6),
            window=label_cfg.get("temporal_window", 2),
            min_support=label_cfg.get("temporal_min_support", 2),
            empty_pos=label_cfg.get("empty_pos", "background"),
        )
        for i, r in enumerate(recs):
            stem = Path(r.frame_path).stem
            if stem in reviewed:
                final[r.frame_path] = reviewed[stem]
                continue
            final[r.frame_path] = constrained[i] if constrained is not None else None
            candidates.append(Candidate(r, (constrained[i] or []) if constrained else [],
                                        priority(r, per_frame[i], fused[i])))
    return final, candidates


def write_pseudo_labels(records: Sequence[FrameRecord], labels: dict[str, list[Det] | None],
                        labels_root: str | Path, splits: Sequence[str] = ("train",)) -> dict[str, list[Path]]:
    """Nhu `write_pseudo_dataset` nhung KHONG copy anh: ghi nhan vao `<labels_root>/<tap>/...`
    (`pv2/data/label_clean.py: clean_label_path`), tra ve duong dan anh goc de dua vao danh sach."""
    from ...data.label_clean import clean_label_path
    written: dict[str, list[Path]] = defaultdict(list)
    for r in records:
        if r.split not in splits:
            continue
        dets = labels.get(r.frame_path)
        if dets is None:
            continue
        write_yolo_labels(clean_label_path(r.frame_path, labels_root, r.split), dets)
        written[r.split].append(Path(r.frame_path))
    return dict(written)


def write_pseudo_dataset(records: Sequence[FrameRecord], labels: dict[str, list[Det] | None],
                         out_dir: str | Path, splits: Sequence[str] = ("train",)) -> dict[str, list[Path]]:
    """Copy anh + ghi nhan YOLO vao `out_dir/<split>/{images,labels}`. Bo khung bi loai (None)."""
    out = Path(out_dir)
    written: dict[str, list[Path]] = defaultdict(list)
    for r in records:
        if r.split not in splits:
            continue
        dets = labels.get(r.frame_path)
        if dets is None:
            continue
        src = Path(r.frame_path)
        img_dst = out / r.split / "images" / src.name
        img_dst.parent.mkdir(parents=True, exist_ok=True)
        if not img_dst.exists():
            shutil.copyfile(src, img_dst)
        write_yolo_labels(out / r.split / "labels" / f"{src.stem}.txt", dets)
        written[r.split].append(img_dst)
    return dict(written)
