"""Chay Tier 0 + Tier 1 tren video va ghi log TUNG KHUNG — "chay 1 lan, danh gia nhieu lan".

Cung meo da dung o `tune_gate.py` (docs/04): chay model nang 1 lan, luu gia tri tho ra CSV,
sau do moi phuong an Tier 2 (luat cung, fuzzy, GBT, MIL) va moi bo nguong deu tinh lai tren CSV
ma khong phai chay lai YOLO.

Detector chay tren **moi** khung (khong chi khi Tier 0 thuc) de con danh gia Tier 2 doc lap voi
Tier 0; co `awake` duoc ghi kem nen van mo phong duoc cascade that khi tinh chi so.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Callable, Sequence

import cv2
import numpy as np

from .. import FIRE, SMOKE
from ..common.boxes import Det
from ..tier0.mog2_gate import GateConfig, Mog2Gate

FrameDetector = Callable[[np.ndarray], list[Det]]

LOG_FIELDS = ["video_id", "frame_idx", "t_sec", "awake", "woke_up", "is_ir", "motion", "flicker_energy",
              "gate_flicker_freq", "n_fire", "n_smoke", "max_conf_fire", "max_conf_smoke", "area_fire",
              "area_smoke", "luma_in_boxes", "boxes"]


class YoloFrameDetector:
    """Tier 1 tren mang numpy (BGR). conf thap vi Tier 2 loc phia sau (slide 14)."""

    def __init__(self, weights: str, imgsz: int = 640, conf: float = 0.25, device=None):
        from ultralytics import YOLO
        self.model, self.imgsz, self.conf, self.device = YOLO(weights), imgsz, conf, device

    def __call__(self, frame_bgr: np.ndarray) -> list[Det]:
        r = self.model.predict(frame_bgr, imgsz=self.imgsz, conf=self.conf, device=self.device, verbose=False)[0]
        if r.boxes is None or not len(r.boxes):
            return []
        return [Det(int(c), *map(float, b), float(s), "yolo") for b, c, s in
                zip(r.boxes.xyxyn.cpu().numpy(), r.boxes.cls.cpu().numpy(), r.boxes.conf.cpu().numpy())]


def _union_area(dets: Sequence[Det], shape=(90, 160)) -> float:
    """Dien tich hop (khong dem trung phan chong lap) tren luoi tho."""
    if not dets:
        return 0.0
    h, w = shape
    m = np.zeros(shape, bool)
    for d in dets:
        m[int(d.y1 * h):max(int(d.y1 * h) + 1, int(np.ceil(d.y2 * h))),
          int(d.x1 * w):max(int(d.x1 * w) + 1, int(np.ceil(d.x2 * w)))] = True
    return float(m.mean())


def _luma_in(gray: np.ndarray, dets: Sequence[Det]) -> float:
    if not dets:
        return float("nan")
    h, w = gray.shape
    vals = [gray[int(d.y1 * h):max(int(d.y1 * h) + 1, int(d.y2 * h)),
                 int(d.x1 * w):max(int(d.x1 * w) + 1, int(d.x2 * w))].mean() for d in dets]
    return float(np.mean(vals))


def log_video(video_path: str | Path, detector: FrameDetector, out_csv: str | Path, *, video_id: str | None = None,
              target_fps: float | None = None, gate_cfg: GateConfig | None = None) -> int:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise IOError(f"Khong mo duoc video: {video_path}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    step = max(1, int(round(src_fps / target_fps))) if target_fps else 1
    fps = src_fps / step
    gate = Mog2Gate(fps, gate_cfg)
    vid = video_id or Path(video_path).stem
    out = Path(out_csv)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = idx = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        w.writeheader()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % step:
                idx += 1
                continue
            g = gate.process(frame)
            dets = detector(frame)
            fire = [d for d in dets if d.cls == FIRE]
            smoke = [d for d in dets if d.cls == SMOKE]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            w.writerow({
                "video_id": vid, "frame_idx": n, "t_sec": round(idx / src_fps, 3),
                "awake": int(g.awake), "woke_up": int(g.woke_up), "is_ir": int(g.is_ir),
                "motion": round(g.values["motion"], 6), "flicker_energy": round(g.values["flicker_energy"], 4),
                "gate_flicker_freq": round(g.values["flicker_freq"], 3),
                "n_fire": len(fire), "n_smoke": len(smoke),
                "max_conf_fire": round(max((d.score for d in fire), default=0.0), 4),
                "max_conf_smoke": round(max((d.score for d in smoke), default=0.0), 4),
                "area_fire": round(_union_area(fire), 6), "area_smoke": round(_union_area(smoke), 6),
                "luma_in_boxes": round(_luma_in(gray, dets), 3),
                "boxes": json.dumps([[d.cls, round(d.x1, 4), round(d.y1, 4), round(d.x2, 4), round(d.y2, 4),
                                      round(d.score, 3)] for d in dets]),
            })
            n += 1
            idx += 1
    cap.release()
    meta = out.with_suffix(".json")
    meta.write_text(json.dumps({"video_id": vid, "fps": fps, "frames": n, "source": str(video_path)}), encoding="utf-8")
    return n
