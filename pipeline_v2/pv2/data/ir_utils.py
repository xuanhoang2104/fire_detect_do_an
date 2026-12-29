"""Nhan dien khung hong ngoai (IR) cua camera dan dung.

Khi chuyen sang che do dem, EZVIZ phat anh xam nhung van dong goi 3 kenh BGR — ba kenh gan
nhu bang nhau. Do bao hoa (S trong HSV) vi the ~0 tren toan anh. docs/04 da do: 3/4 video
dem co lan ca khung mau lan khung IR trong cung 1 video, nen phai gan co **theo tung khung**,
khong theo video.
"""
from __future__ import annotations

import cv2
import numpy as np


def colorfulness(frame_bgr: np.ndarray) -> float:
    """Trung binh do lech giua cac kenh mau (0 voi anh xam tuyet doi)."""
    f = frame_bgr.astype(np.float32)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    return float((np.abs(r - g).mean() + np.abs(g - b).mean() + np.abs(r - b).mean()) / 3.0)


def mean_saturation(frame_bgr: np.ndarray) -> float:
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    return float(hsv[..., 1].mean())


def is_ir_frame(frame_bgr: np.ndarray, max_colorfulness: float = 4.0) -> bool:
    """True neu khung gan nhu khong co mau.

    Dung do lech kenh thay vi do bao hoa: vung toi cua anh mau co S cao bat thuong (chia cho V
    nho), con do lech kenh thi on dinh hon. Nguong 4.0 (thang 0-255) — chinh lai tren video that
    bang `scripts/data/01_ingest.py --report-ir`.
    """
    if frame_bgr.ndim == 2 or frame_bgr.shape[2] == 1:
        return True
    small = cv2.resize(frame_bgr, (160, 90), interpolation=cv2.INTER_AREA)
    return colorfulness(small) < max_colorfulness
