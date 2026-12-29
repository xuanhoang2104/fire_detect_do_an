"""Bien anh mau co nhan thanh anh "gia hong ngoai" (thi nghiem C3).

Mo phong nhung gi docs/12 va slide 20 da quan sat tren EZVIZ ban dem:
1. Mat het mau (3 kenh bang nhau).
2. Nguon sang manh (ngon lua) bi chay trang thanh vet sang lon hon vat that (blooming).
3. Tuong phan thap, nhieu hat cua cam bien tang khuech dai.
4. Hoi mo do nen nen H.264 bitrate thap.

Nhan bbox giu nguyen vi hinh hoc khong doi. Gia-IR khong thay duoc anh IR that — nen thi nghiem
C3 phai danh gia tren **khung IR that da duyet** (giai doan B), khong tren anh gia-IR.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np


def to_pseudo_ir(img_bgr: np.ndarray, rng: np.random.Generator | None = None,
                 bloom_thresh: int = 200, contrast: tuple[float, float] = (0.55, 0.85),
                 noise_sigma: tuple[float, float] = (4.0, 12.0), blur_prob: float = 0.5) -> np.ndarray:
    rng = rng or np.random.default_rng()
    # Cam bien IR nhay voi do + can hong ngoai hon xanh duong: trong so lech ve kenh R.
    b, g, r = [c.astype(np.float32) for c in cv2.split(img_bgr)]
    gray = 0.15 * b + 0.35 * g + 0.50 * r

    bright = (gray > bloom_thresh).astype(np.float32)
    if bright.any():
        k = int(rng.integers(7, 21)) | 1
        glow = cv2.GaussianBlur(bright, (k, k), 0)
        gray = np.maximum(gray, 255.0 * np.clip(glow * 1.5, 0, 1))

    c = rng.uniform(*contrast)
    gray = (gray - gray.mean()) * c + gray.mean() * rng.uniform(0.8, 1.1)
    gray += rng.normal(0, rng.uniform(*noise_sigma), gray.shape)
    if rng.random() < blur_prob:
        gray = cv2.GaussianBlur(gray, (3, 3), 0)
    gray = np.clip(gray, 0, 255).astype(np.uint8)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def make_pseudo_ir_split(images: Sequence[Path], out_dir: str | Path, fraction: float = 0.3,
                         seed: int = 42) -> list[Path]:
    """Sinh ban gia-IR cho `fraction` so anh (anh goc van giu trong tap train).

    Anh va nhan ghi vao `out_dir/images`, `out_dir/labels` voi tien to `pir__`.
    """
    rng = np.random.default_rng(seed)
    out = Path(out_dir)
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "labels").mkdir(parents=True, exist_ok=True)
    chosen = [p for p in images if rng.random() < fraction]
    written = []
    for p in chosen:
        img = cv2.imread(str(p))
        if img is None:
            continue
        dst = out / "images" / f"pir__{p.name}"
        cv2.imwrite(str(dst), to_pseudo_ir(img, rng))
        lbl = Path(str(p.parent).replace("images", "labels")) / f"{p.stem}.txt"
        dst_lbl = out / "labels" / f"pir__{p.stem}.txt"
        if lbl.exists():
            shutil.copyfile(lbl, dst_lbl)
        else:
            dst_lbl.write_text("", encoding="utf-8")
        written.append(dst)
    return written
