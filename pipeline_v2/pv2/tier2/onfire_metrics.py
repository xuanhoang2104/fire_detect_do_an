"""Chi so muc video theo giao thuc ONFIRE 2023 (Gragnaniello et al., JAIHC 2024) — docs/06 muc 3.

g = giay bat dau chay that, p = giay he thong canh bao dau tien, dt = 5 giay.
- TP: video duong, p >= max(0, g - dt)
- FP: video am co canh bao bat ky; HOAC video duong canh bao qua som (p < max(0, g - dt))
- FN: video duong khong canh bao
- D : trung binh |p - g| tren cac TP
Them: FPR theo tung loai nhieu (diem nhan cua do an, docs/01 muc 5).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Mapping


@dataclass
class VideoGT:
    video_id: str
    fire_start: float | None   # None = video am
    category: str = ""


def onfire_metrics(alarms: Mapping[str, float | None], gts: Mapping[str, VideoGT], delta: float = 5.0) -> dict:
    tp = fp = fn = tn = 0
    delays = []
    per_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [so canh bao, so video] cho video am
    for vid, gt in gts.items():
        p = alarms.get(vid)
        if gt.fire_start is None:
            per_cat[gt.category][1] += 1
            if p is not None:
                fp += 1
                per_cat[gt.category][0] += 1
            else:
                tn += 1
            continue
        g = gt.fire_start
        if p is None:
            fn += 1
        elif p >= max(0.0, g - delta):
            tp += 1
            delays.append(abs(p - g))
        else:
            fp += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    n_neg = sum(1 for g in gts.values() if g.fire_start is None)
    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": precision, "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        "mean_delay_s": sum(delays) / len(delays) if delays else float("nan"),
        "fpr_videos": (sum(v[0] for v in per_cat.values()) / n_neg) if n_neg else float("nan"),
        "fpr_by_category": {c: v[0] / v[1] for c, v in per_cat.items() if v[1]},
    }
