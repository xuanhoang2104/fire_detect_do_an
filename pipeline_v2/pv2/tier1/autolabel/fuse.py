"""Gop box tu nhieu teacher (Weighted Boxes Fusion) + rang buoc nhan muc video.

WBF: Solovyev, Wang, Gabruseva (2021), "Weighted boxes fusion: Ensembling boxes from different
object detection models", Image and Vision Computing 107, 104117. Khac NMS (giu 1 box, bo phan
con lai), WBF lay trung binh toa do co trong so diem, nen box gop chinh xac hon tung box le — va
diem bi giam neu chi it teacher dong y, dung tinh than "phieu bau".
"""
from __future__ import annotations

from collections import defaultdict
from typing import Mapping, Sequence

import numpy as np

from ...common.boxes import Det, iou


def weighted_boxes_fusion(per_model: Sequence[Sequence[Det]], weights: Sequence[float] | None = None,
                          iou_thr: float = 0.55, skip_thr: float = 0.0) -> list[Det]:
    """WBF cho 1 anh. `per_model[m]` = danh sach box cua teacher m."""
    n_models = len(per_model)
    weights = list(weights) if weights is not None else [1.0] * n_models
    by_cls: dict[int, list[tuple[Det, float]]] = defaultdict(list)
    for m, dets in enumerate(per_model):
        for d in dets:
            if d.score >= skip_thr:
                by_cls[d.cls].append((d, d.score * weights[m]))

    fused: list[Det] = []
    for cls, items in by_cls.items():
        items.sort(key=lambda t: t[1], reverse=True)
        clusters: list[list[tuple[Det, float]]] = []
        reps: list[Det] = []
        for d, s in items:
            best, best_iou = -1, iou_thr
            for i, rep in enumerate(reps):
                v = iou(d, rep)
                if v > best_iou:
                    best, best_iou = i, v
            if best < 0:
                clusters.append([(d, s)])
                reps.append(d)
            else:
                clusters[best].append((d, s))
                reps[best] = _average(clusters[best], cls)
        for cluster, rep in zip(clusters, reps):
            # So teacher khac nhau dong y (khong dem 2 box cua cung 1 teacher 2 lan)
            n_agree = len({d.source for d, _ in cluster}) or 1
            mean_score = sum(s for _, s in cluster) / len(cluster)
            score = mean_score * min(n_agree, n_models) / n_models
            fused.append(Det(cls, rep.x1, rep.y1, rep.x2, rep.y2, float(score), "wbf"))
    return fused


def _average(cluster: list[tuple[Det, float]], cls: int) -> Det:
    w = np.array([s for _, s in cluster], dtype=np.float64)
    coords = np.array([[d.x1, d.y1, d.x2, d.y2] for d, _ in cluster], dtype=np.float64)
    x1, y1, x2, y2 = (coords * w[:, None]).sum(0) / w.sum()
    return Det(cls, float(x1), float(y1), float(x2), float(y2), float(w.mean()), "wbf")


def fill_gaps(fused: Sequence[Det], propagated: Sequence[Det], iou_thr: float = 0.3) -> list[Det]:
    """Them box lan truyen (SAM 2) chi khi chua co box cung lop chong len no."""
    out = list(fused)
    for p in propagated:
        if not any(f.cls == p.cls and iou(f, p) >= iou_thr for f in out):
            out.append(p)
    return out


def temporal_support(frames: Sequence[Sequence[Det]], window: int = 2, min_support: int = 2,
                     iou_thr: float = 0.1) -> list[list[Det]]:
    """Giu box chi khi no "ton tai" o >= min_support khung trong [i-window, i+window] (tinh ca chinh no).

    Lua/khoi that ben vung theo thoi gian; box nhieu ngau nhien thi khong. Dung cho video `pos`.
    `frames` phai sap theo thoi gian.
    """
    out = []
    for i, dets in enumerate(frames):
        keep = []
        lo, hi = max(0, i - window), min(len(frames), i + window + 1)
        for d in dets:
            support = 1
            for j in range(lo, hi):
                if j != i and any(o.cls == d.cls and iou(o, d) >= iou_thr for o in frames[j]):
                    support += 1
            if support >= min_support:
                keep.append(d)
        out.append(keep)
    return out


Threshold = float | Mapping[int, float]  # 1 nguong chung hoac nguong rieng tung lop (hieu chinh tren valid)


def _thr(t: Threshold, cls: int) -> float:
    return float(t) if isinstance(t, (int, float)) else float(t[cls])


def apply_video_label(frames: Sequence[Sequence[Det]], video_label: str, *, pos_min_score: Threshold = 0.35,
                      unknown_min_score: Threshold = 0.6, window: int = 2, min_support: int = 2,
                      empty_pos: str = "background") -> list[list[Det] | None] | None:
    """Ap nhan yeu muc video len box cua tung khung (frames sap theo thoi gian).

    - neg_clean      -> moi khung thanh anh nen (danh sach rong) — chac chan dung vi video
                        khong co khoi/lua vat ly.
    - neg_smoke_like -> None: loai khoi tap YOLO (docs/02 §4b, tranh mau thuan nhan).
    - pos            -> nguong vua + ho tro thoi gian. `empty_pos="exclude"`: khung khong con box nao
                        -> None (loai) thay vi anh nen, vi teacher bo sot lua (vd lua tren camera hong
                        ngoai) se thanh nhan nen SAI — nguyen tac "ignore" vung khong chac (Unbiased
                        Teacher, Liu et al. ICLR 2021). Do 04/10/2026: khung nen cua UCF Arson chua xe dang chay.
    - unknown        -> nguong cao; anh don le khong co ho tro thoi gian (khung rong luon bi loai
                        khi `empty_pos="exclude"`: khong biet chac la nen).
    Nguong co the la dict {lop: nguong} (hieu chinh precision tren valid, `calibrate.py`).
    """
    if video_label == "neg_clean":
        return [[] for _ in frames]
    if video_label == "neg_smoke_like":
        return None
    if video_label == "pos":
        kept = [[d for d in dets if d.score >= _thr(pos_min_score, d.cls)] for dets in frames]
        kept = temporal_support(kept, window, min_support) if len(frames) > 1 else kept
    elif video_label == "unknown":
        kept = [[d for d in dets if d.score >= _thr(unknown_min_score, d.cls)] for dets in frames]
    else:
        raise ValueError(f"video_label khong hop le: {video_label}")
    if empty_pos == "exclude":
        return [k if k else None for k in kept]
    return kept
