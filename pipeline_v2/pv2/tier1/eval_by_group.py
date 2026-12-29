"""Danh gia detector tach theo nhom: nguon du lieu, ngay/IR, kich thuoc box.

Mo rong cach chan doan da lam o docs/04 (tach theo nguon tim ra D-Fire keo tut recall). Dung
chung de: (1) bao cao C0–C5, (2) chan cong Grounding DINO (AP50 duoi nguong -> tat).

AP50 kieu VOC (noi suy moi diem), tinh rieng tung lop roi lay trung binh.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Mapping, Sequence

import numpy as np

from ..common.boxes import Det, iou

SIZE_BUCKETS = (("small", 0.0, 0.01), ("medium", 0.01, 0.1), ("large", 0.1, 1.01))


def size_bucket(d: Det) -> str:
    for name, lo, hi in SIZE_BUCKETS:
        if lo <= d.area < hi:
            return name
    return "large"


def match(preds: Sequence[Det], gts: Sequence[Det], cls: int, iou_thr: float = 0.5
          ) -> tuple[list[tuple[float, bool]], list[bool]]:
    """Ghep tham lam theo diem giam dan. Tra ve ([(diem, dung?)], [gt da duoc ghep?])."""
    p = sorted((d for d in preds if d.cls == cls), key=lambda d: -d.score)
    g = [d for d in gts if d.cls == cls]
    used = [False] * len(g)
    out = []
    for d in p:
        best, bi = iou_thr, -1
        for j, gt in enumerate(g):
            if not used[j]:
                v = iou(d, gt)
                if v >= best:
                    best, bi = v, j
        if bi >= 0:
            used[bi] = True
        out.append((d.score, bi >= 0))
    return out, used


def average_precision(scored: list[tuple[float, bool]], n_gt: int) -> float:
    if n_gt == 0:
        return float("nan")
    if not scored:
        return 0.0
    scored = sorted(scored, key=lambda s: -s[0])
    tp = np.cumsum([s[1] for s in scored])
    fp = np.cumsum([not s[1] for s in scored])
    recall = tp / n_gt
    precision = tp / np.maximum(tp + fp, 1e-9)
    mrec = np.concatenate([[0.0], recall, [1.0]])
    mpre = np.concatenate([[0.0], precision, [0.0]])
    for i in range(len(mpre) - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]).sum())


def evaluate(preds: Mapping[str, Sequence[Det]], gts: Mapping[str, Sequence[Det]], classes: Sequence[int] = (0, 1),
             conf: float = 0.25, iou_thr: float = 0.5) -> dict:
    """Chi so tong: AP50 tung lop, recall/precision tai nguong `conf` (nguong trien khai)."""
    res = {}
    for c in classes:
        scored, n_gt, tp_at, fp_at = [], 0, 0, 0
        for k, g in gts.items():
            s, used = match(preds.get(k, []), g, c, iou_thr)
            scored += s
            n_gt += len(used)
            tp_at += sum(1 for sc, ok in s if ok and sc >= conf)
            fp_at += sum(1 for sc, ok in s if not ok and sc >= conf)
        res[c] = {"ap50": average_precision(scored, n_gt), "n_gt": n_gt,
                  "recall": tp_at / n_gt if n_gt else float("nan"),
                  "precision": tp_at / (tp_at + fp_at) if tp_at + fp_at else float("nan")}
    aps = [v["ap50"] for v in res.values() if not np.isnan(v["ap50"])]
    res["map50"] = float(np.mean(aps)) if aps else float("nan")
    return res


def evaluate_by(preds, gts, group_of: Callable[[str], str], **kw) -> dict[str, dict]:
    """Tach anh theo `group_of(key)` (vd nguon, 'ir'/'day') roi danh gia tung nhom."""
    groups: dict[str, list[str]] = defaultdict(list)
    for k in gts:
        groups[group_of(k)].append(k)
    return {g: evaluate({k: preds.get(k, []) for k in ks}, {k: gts[k] for k in ks}, **kw)
            for g, ks in sorted(groups.items())}


def recall_by_size(preds, gts, classes=(0, 1), conf: float = 0.25, iou_thr: float = 0.5) -> dict[str, float]:
    """Recall theo kich thuoc box GT — kiem chung gia thuyet "lua nho/xa" cua C1 (imgsz 960)."""
    hit, tot = defaultdict(int), defaultdict(int)
    for k, g in gts.items():
        p = [d for d in preds.get(k, []) if d.score >= conf]
        for c in classes:
            _, used = match(p, g, c, iou_thr)
            for gt, ok in zip([d for d in g if d.cls == c], used):
                b = size_bucket(gt)
                tot[b] += 1
                hit[b] += int(ok)
    return {b: hit[b] / tot[b] for b in tot}
