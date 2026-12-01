"""Gia lap anh hong ngoai ban dem tu anh mau da gan nhan - GIU NGUYEN nhan.

Anh xam thuong khong du: lan train yolov8n_night_v1 (mau + xam + hong ngoai that) van bo sot gan het
lua o video hong ngoai test. Do truc tiep, anh hong ngoai that khac anh xam thuong o:

    ti le diem anh trang chay (>= 245) trong box lua   0.380  vs  0.024   <- khac biet lon nhat
    do sang trung binh trong box lua                   187    vs  135
    nhieu cao tan                                      13.4   vs  6.1
    do sang trung binh toan anh                        100    vs  76
    do sang ria / tam                                  0.85

Bien doi duoi day tai tao dung 5 dac diem do (tham so ngau nhien quanh gia tri do that).
Spec: docs/superpowers/specs/2026-10-01-irsim-design.md
"""

from __future__ import annotations

import zlib
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from firesmoke.config import load_config
from firesmoke.data.gray import Progress, convert_split
from firesmoke.edge_gate.color_mask import fire_mask_ycbcr

IRSIM_PREFIX = "irsim__"
FIRE_CLASS = 0
YCBCR_BONUS = 60.0  # diem cong cho diem anh co mau lua: uu tien chung khi chon loi lua


@lru_cache(maxsize=1)
def _fire_color_params() -> dict:
    return load_config("cascade")["tier0_edge_gate"]["color_mask"]["fire"]


def fire_boxes_from_label(label_text: str) -> list[tuple[float, float, float, float]]:
    """Box lop fire (cx, cy, w, h chuan hoa) tu noi dung file nhan YOLO."""
    boxes = []
    for line in label_text.splitlines():
        fields = line.split()
        if len(fields) == 5 and int(float(fields[0])) == FIRE_CLASS:
            boxes.append(tuple(float(v) for v in fields[1:]))
    return boxes


def to_ir_like(image_bgr: np.ndarray, fire_boxes: list[tuple[float, float, float, float]],
               rng: np.random.Generator) -> np.ndarray:
    """Anh BGR -> anh xam uint8 giong anh hong ngoai cua camera EZVIZ ban dem."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape

    # 1. Do sang / tuong phan toan anh ve muc anh hong ngoai that (~100)
    out = (gray - gray.mean()) * rng.uniform(0.7, 1.0) + rng.uniform(85, 115)

    # 2. Toi ria RAT NHE: do that (goc/tam, cung cach do) camera EZVIZ = 0.97. Anh cong khai chua bien doi
    #    da co goc/tam 0.88 do bo cuc (lua sang o giua) - phan chenh do khong phai viec cua bien doi anh.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 2  # 0 o tam, 1 o goc
    out *= 1 - (1 - rng.uniform(0.92, 1.0)) * r2

    # 3. Nhieu cam bien. YOLO thu anh ve 640 px -> thu nho lam min nhieu theo ti le thu nho, nen nhan
    #    sigma voi ti le do de muc nhieu MODEL NHIN THAY khong phu thuoc anh goc. Khoang 12-19 do tren 300
    #    anh mau: nhieu cao tan o 640 px = 13.36, trung anh hong ngoai that (13.36).
    downscale = max(1.0, max(h, w) / 640)
    out = np.clip(out + rng.normal(0, rng.uniform(12, 19) * downscale, out.shape), 0, 255)

    # 4. Lua chay trang - lam SAU nhieu vi vung chay trang o anh that phang 255, khong co nhieu.
    #    Chon f = 25-50% diem anh "sang nhat, uu tien co mau lua" trong box. Khong dung rieng YCbCr:
    #    do tren 554 box lua, mat na YCbCr chi phu trung vi 9.2% box, 30% box gan nhu khong co diem nao.
    if fire_boxes:
        flame_color = fire_mask_ycbcr(image_bgr, **_fire_color_params()) > 0
        core = np.zeros((h, w), np.float32)
        for cx, cy, bw, bh in fire_boxes:
            x1, x2 = max(0, int((cx - bw / 2) * w)), min(w, int((cx + bw / 2) * w))
            y1, y2 = max(0, int((cy - bh / 2) * h)), min(h, int((cy + bh / 2) * h))
            if x2 <= x1 or y2 <= y1:
                continue
            score = gray[y1:y2, x1:x2] + YCBCR_BONUS * flame_color[y1:y2, x1:x2]
            score = score + rng.uniform(0, 1e-3, score.shape)  # pha hoa: vung dong mau van chon dung f
            k = max(1, round(rng.uniform(0.25, 0.50) * score.size))
            threshold = np.partition(score.ravel(), -k)[-k]
            core[y1:y2, x1:x2] = np.maximum(core[y1:y2, x1:x2], score >= threshold)
        glow = cv2.GaussianBlur(core, (0, 0), sigmaX=max(1.5, 0.01 * max(h, w)))
        alpha = np.maximum(core, glow)  # loi = 255 tuyet doi, quang sang mem xung quanh
        out = out * (1 - alpha) + 255 * alpha

    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def irsim_transform(image_bgr: np.ndarray, label_text: str, file_name: str) -> np.ndarray:
    """Ngau nhien gieo theo ten file -> chay lai ra dung anh cu."""
    rng = np.random.default_rng(zlib.crc32(file_name.encode("utf-8")))
    return to_ir_like(image_bgr, fire_boxes_from_label(label_text), rng)


def convert_split_to_irsim(src_split: Path, dst_split: Path, overwrite: bool = False,
                           progress: Progress | None = None, progress_every: int = 500) -> dict[str, int]:
    return convert_split(src_split, dst_split, IRSIM_PREFIX, irsim_transform, overwrite,
                         progress, progress_every)
