"""Hieu chinh nguong nhan gia RIENG TUNG LOP tren tap valid co nhan that.

Thay vi 1 nguong chung (0.35 cho moi lop), chon nguong nho nhat sao cho nhan gia (sau WBF cac teacher)
dat precision muc tieu tren valid. Cung tinh than nguong thich nghi theo lop cua Consistent-Teacher
(GMM, Wang et al. CVPR 2023) va Label Matching (Chen et al. CVPR 2022): diem tin cay cua lua va khoi
khong cung thang do, nen 1 nguong chung vua cat nham box tot cua lop nay vua de lot box xau cua lop kia.
"""
from __future__ import annotations

from typing import Mapping, Sequence

import numpy as np

from ...common.boxes import Det
from ..eval_by_group import match


def threshold_for_precision(scored: Sequence[tuple[float, bool]], target: float,
                            floor: float = 0.05, ceil: float = 0.95) -> tuple[float, float, float]:
    """(nguong, precision, ti le box dung con giu) — nguong nho nhat co precision(>= nguong) >= target."""
    if not scored:
        return ceil, float("nan"), 0.0
    s = sorted(scored, key=lambda x: -x[0])
    tp = np.cumsum([ok for _, ok in s])
    prec = tp / np.arange(1, len(s) + 1)
    total_tp = tp[-1] if tp[-1] > 0 else 1
    best = None
    for i in range(len(s)):  # giam dan theo diem: giu nguong thap nhat con dat precision
        if prec[i] >= target and floor <= s[i][0] <= ceil:
            best = i
    if best is None:
        return ceil, float(prec[0]), 0.0
    return float(s[best][0]), float(prec[best]), float(tp[best] / total_tp)


def calibrate(preds: Mapping[str, Sequence[Det]], gts: Mapping[str, Sequence[Det]], target: float,
              classes: Sequence[int] = (0, 1), iou_thr: float = 0.5) -> dict[int, dict]:
    out = {}
    for c in classes:
        scored = []
        for k, g in gts.items():
            s, _ = match(preds.get(k, []), g, c, iou_thr)
            scored += s
        t, p, keep = threshold_for_precision(scored, target)
        out[c] = {"threshold": t, "precision": p, "recall_of_tp": keep}
    return out
