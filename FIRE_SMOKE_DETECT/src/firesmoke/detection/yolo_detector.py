"""Chay suy luan YOLO da train.

BUOC: 6 (train) / 9 (dung trong app)
TRAIN QUA: scripts/train_yolo.py
DANH GIA QUA: scripts/eval_yolo.py, scripts/eval_test_sets.py
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Detection:
    """Mot vung lua/khoi ma YOLO tim thay."""

    cls_name: str                                  # "fire" hoac "smoke"
    confidence: float                              # 0-1
    bbox_xyxy: tuple[float, float, float, float]   # (x1, y1, x2, y2) tinh bang pixel

    def area_ratio(self, frame_height: int, frame_width: int) -> float:
        """Ti le dien tich bbox so voi ca khung hinh (0-1).

        Chuan hoa de nguong o Tier 2 (toc do lan rong) khong phu thuoc do phan giai camera.
        """
        x1, y1, x2, y2 = self.bbox_xyxy
        return max(0.0, x2 - x1) * max(0.0, y2 - y1) / float(frame_height * frame_width)


class YoloDetector:
    """Boc goi Ultralytics YOLO cho tien dung trong pipeline."""

    def __init__(
        self,
        weights_path: str | Path,
        conf_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        imgsz: int = 640,
        model=None,
    ):
        """Nap model da train (runs/detect/<ten>/weights/best.pt).

        conf_threshold de THAP (0.25): da co bo quyet dinh theo thoi gian loc lai, o day uu tien
        khong bo sot dam chay nho.
        model: chi dung trong test (doi tuong gia co .predict) - de None thi nap that tu weights_path.
        """
        if model is None:
            from ultralytics import YOLO  # nap muon: import ultralytics mat vai giay

            model = YOLO(str(weights_path))
        self.model = model
        self.weights_path = Path(weights_path)
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.imgsz = imgsz

    def detect(self, frame_bgr: np.ndarray) -> list[Detection]:
        """Tim tat ca vung lua/khoi trong 1 khung hinh (verbose=False de khong in log moi khung)."""
        result = self.model.predict(frame_bgr, conf=self.conf_threshold, iou=self.iou_threshold,
                                    imgsz=self.imgsz, verbose=False)[0]
        boxes = result.boxes
        cls = np.asarray(_to_numpy(boxes.cls)).reshape(-1)
        conf = np.asarray(_to_numpy(boxes.conf)).reshape(-1)
        xyxy = np.asarray(_to_numpy(boxes.xyxy)).reshape(-1, 4)
        return [
            Detection(result.names[int(c)], float(p), tuple(float(v) for v in b))
            for c, p, b in zip(cls, conf, xyxy)
        ]

    def detect_best(self, frame_bgr: np.ndarray) -> Detection | None:
        """Vung co do tin cay cao nhat, hoac None neu khong tim thay gi.

        HAN CHE: chi theo doi 1 vung - 2 dam chay rieng biet thi bo qua dam yeu hon.
        """
        detections = self.detect(frame_bgr)
        return max(detections, key=lambda d: d.confidence, default=None)


def _to_numpy(values):
    """Tensor (GPU/CPU) cua Ultralytics -> numpy; mang numpy thi giu nguyen."""
    return values.cpu().numpy() if hasattr(values, "cpu") else values
