"""Chay detector tren video (co cache) va danh gia bo bam dam chay — dung chung cho 15_track_video.py va
16_tune_tracker.py."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import cv2

from ..common.boxes import Det
from .fire_track import TrackCfg, continuity, run_tracker


def crop_frame(f, crop):
    if not crop:
        return f
    h, w = f.shape[:2]
    x, y, cw, ch = crop
    return f[int(y * h) + 3:int((y + ch) * h) - 3, int(x * w) + 3:int((x + cw) * w) - 3]


def detect_video(video: str, weights: str, imgsz: int, stride: int, crop, conf: float, cache: Path,
                 model=None) -> dict:
    key = {"video": str(Path(video).resolve()), "weights": str(weights), "imgsz": imgsz, "stride": stride,
           "crop": crop, "conf": conf}
    if cache.exists():
        d = json.loads(cache.read_text(encoding="utf-8"))
        if d.get("key") == key:
            return d
    if model is None:
        from ultralytics import RTDETR, YOLO
        model = RTDETR(weights) if "rtdetr" in str(weights).lower() else YOLO(weights)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frames, buf, idx, i = [], [], [], 0

    def flush():
        for j, r in zip(idx, model.predict(buf, imgsz=imgsz, conf=conf, verbose=False)):
            b = r.boxes
            frames.append({"t": round(j / fps, 3), "dets": [[int(c), float(s), *map(float, xy)] for c, s, xy in
                                                         zip(b.cls.tolist(), b.conf.tolist(), b.xyxyn.tolist())]})
        buf.clear(), idx.clear()

    while True:
        ok, f = cap.read()
        if not ok:
            break
        if i % stride == 0:
            buf.append(crop_frame(f, crop))
            idx.append(i)
            if len(buf) == 32:
                flush()
        i += 1
    if buf:
        flush()
    d = {"key": key, "fps": fps, "frames": frames}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(d), encoding="utf-8")
    return d


def to_seq(d: dict) -> list[tuple[float, list[Det]]]:
    return [(f["t"], [Det(c, x1, y1, x2, y2, s) for c, s, x1, y1, x2, y2 in f["dets"]]) for f in d["frames"]]


def evaluate(d: dict, cfg: TrackCfg, fire: Sequence, clear: Sequence, seq=None):
    out = run_tracker(seq if seq is not None else to_seq(d), cfg)
    series = [(t, on) for t, on, _ in out]
    dt = (series[1][0] - series[0][0]) if len(series) > 1 else 0.0
    res = {"lua": [{"doan": list(s), **continuity(series, *s)} for s in fire],
           "bao_nham_s": sum(dt for t, on in series if on and any(a <= t <= b for a, b in clear)),
           "bao_dau_s": next((t for t, on in series if on), None),
           "thoi_luong_s": series[-1][0] if series else 0.0}
    for th in (0.25, cfg.high):  # moc so sanh: bao theo tung khung, khong bam
        per = [(f["t"], any(c in cfg.classes and s >= th for c, s, *_ in f["dets"])) for f in d["frames"]]
        res[f"tung_khung@{th}"] = [continuity(per, *s)["ti_le"] for s in fire]
    return res, out
