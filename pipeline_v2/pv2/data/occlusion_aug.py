"""Sinh anh huan luyen mo phong LUA BI CHE + LOI CAMERA RE TIEN tu anh co bbox that.

1. Che khuat: dan 1 manh anh nen (do vat trong nha) len 30-70% box lua tu duoi/trai/phai — lua "nam
   sau/duoi" vat. Box chi giu PHAN CON NHIN THAY (cach gan nhan cua FM-Net); phan con lai < `min_vis`
   -> bo box do. Cung tinh than Simple Copy-Paste (Ghiasi et al., CVPR 2021): dan ngau nhien la du.
2. Loi camera (video thu nghiem UL FSRI: 418x288, am tim, chay sang): am mau (nhan kenh), chay sang
   (gamma + tran), do phan giai thap (thu nho roi phong to), nen JPEG manh, mo nhe.
"""
from __future__ import annotations

import random
from typing import Sequence

import cv2
import numpy as np

from ..common.boxes import Det


def color_cast(img: np.ndarray, rng: random.Random) -> np.ndarray:
    # BGR: tang B va R, giam G -> am tim/hong nhu camera FSRI; doi khi am vang
    g = [rng.uniform(1.0, 1.35), rng.uniform(0.75, 1.0), rng.uniform(1.0, 1.3)] if rng.random() < 0.7 else \
        [rng.uniform(0.8, 1.0), rng.uniform(1.0, 1.1), rng.uniform(1.0, 1.25)]
    return np.clip(img.astype(np.float32) * np.array(g, np.float32), 0, 255).astype(np.uint8)


def overexpose(img: np.ndarray, rng: random.Random) -> np.ndarray:
    f = img.astype(np.float32) / 255.0
    f = np.power(f, rng.uniform(0.5, 0.8)) * rng.uniform(1.05, 1.3)  # sang len + tran
    bright = cv2.GaussianBlur(np.clip(f - 0.8, 0, 1), (0, 0), sigmaX=rng.uniform(3, 8))  # loang sang quanh vung chay
    return (np.clip(f + bright * rng.uniform(0.5, 1.5), 0, 1) * 255).astype(np.uint8)


def low_quality(img: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = img.shape[:2]
    tw = rng.randint(320, 480)
    small = cv2.resize(img, (tw, max(8, int(h * tw / w))), interpolation=cv2.INTER_AREA)
    ok, enc = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(25, 60)])
    small = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    if rng.random() < 0.5:
        small = cv2.GaussianBlur(small, (3, 3), 0)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def camera_artifacts(img: np.ndarray, rng: random.Random) -> np.ndarray:
    if rng.random() < 0.7:
        img = color_cast(img, rng)
    if rng.random() < 0.4:
        img = overexpose(img, rng)
    if rng.random() < 0.7:
        img = low_quality(img, rng)
    return img


def occlude(img: np.ndarray, dets: Sequence[Det], occluders: Sequence[np.ndarray], rng: random.Random,
            frac: tuple[float, float] = (0.3, 0.7), min_vis: float = 0.2) -> tuple[np.ndarray, list[Det]]:
    """Che 1 box lua (chon ngau nhien) bang manh anh nen; tra ve (anh, box da cat theo phan nhin thay)."""
    fires = [d for d in dets if d.cls == 0]
    if not fires or not occluders:
        return img, list(dets)
    h, w = img.shape[:2]
    tgt = rng.choice(fires)
    f = rng.uniform(*frac)
    side = rng.choice(("duoi", "duoi", "trai", "phai"))  # "nam duoi/sau vat" la ca hay gap nhat
    bx1, by1, bx2, by2 = tgt.x1 * w, tgt.y1 * h, tgt.x2 * w, tgt.y2 * h
    bw, bh = bx2 - bx1, by2 - by1
    pad = rng.uniform(0.1, 0.5)  # vat che rong hon box mot chut
    if side == "duoi":
        ox1, ox2 = bx1 - pad * bw, bx2 + pad * bw
        oy1, oy2 = by2 - f * bh, by2 + pad * bh
    elif side == "trai":
        ox1, ox2 = bx1 - pad * bw, bx1 + f * bw
        oy1, oy2 = by1 - pad * bh, by2 + pad * bh
    else:
        ox1, ox2 = bx2 - f * bw, bx2 + pad * bw
        oy1, oy2 = by1 - pad * bh, by2 + pad * bh
    ox1, oy1, ox2, oy2 = (int(max(0, ox1)), int(max(0, oy1)), int(min(w, ox2)), int(min(h, oy2)))
    if ox2 - ox1 < 4 or oy2 - oy1 < 4:
        return img, list(dets)
    occ = rng.choice(occluders)
    oh, ow = occ.shape[:2]
    # cat 1 manh ngau nhien cua anh nen co ti le giong vung che
    cw = max(8, int(min(ow, oh * (ox2 - ox1) / max(1, oy2 - oy1))))
    chh = max(8, int(cw * (oy2 - oy1) / max(1, ox2 - ox1)))
    cx, cy = rng.randint(0, max(0, ow - cw)), rng.randint(0, max(0, oh - chh))
    patch = cv2.resize(occ[cy:cy + chh, cx:cx + cw], (ox2 - ox1, oy2 - oy1))
    out = img.copy()
    # mep vat che mem (khong thang tuyet doi) de mo hinh khong hoc "canh thang = vat che"
    mask = np.ones(patch.shape[:2], np.float32)
    k = max(3, (min(patch.shape[:2]) // 10) | 1)
    mask = cv2.GaussianBlur(np.pad(mask, 2), (k, k), 0)[2:-2, 2:-2][..., None]
    out[oy1:oy2, ox1:ox2] = (patch * mask + out[oy1:oy2, ox1:ox2] * (1 - mask)).astype(np.uint8)
    new = []
    for d in dets:  # cat moi box theo vung bi che (chi tru phan che 1 canh -> van la hinh chu nhat)
        x1, y1, x2, y2 = d.x1 * w, d.y1 * h, d.x2 * w, d.y2 * h
        if side == "duoi" and ox1 <= x1 and ox2 >= x2 and oy1 < y2:
            y2 = min(y2, oy1)
        elif side == "trai" and oy1 <= y1 and oy2 >= y2 and ox2 > x1:
            x1 = max(x1, ox2)
        elif side == "phai" and oy1 <= y1 and oy2 >= y2 and ox1 < x2:
            x2 = min(x2, ox1)
        area0 = (d.x2 - d.x1) * w * (d.y2 - d.y1) * h
        if x2 - x1 < 2 or y2 - y1 < 2 or (x2 - x1) * (y2 - y1) < min_vis * area0:
            continue  # gan nhu bi che het -> bo box (khong gan nhan nen: anh nay van co lua)
        new.append(Det(d.cls, x1 / w, y1 / h, x2 / w, y2 / h, d.score))
    return out, new
