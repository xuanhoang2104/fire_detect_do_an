"""Nhanh 1 cua Tier 0: phat hien chuyen dong bang frame differencing.

BUOC: 3  (viet dau tien trong Tier 0 - de nhat, khong can train)

Y TUONG: lua luon chuyen dong. Neu 2 khung hinh lien tiep giong het nhau
(phong trong, khong ai o nha) thi chac chan khong co gi dang xet -> bo qua ngay,
tiet kiem toan bo cac buoc xu ly phia sau.

⚠️ GIA DINH: camera CO DINH, khong xoay. Neu camera rung hoac bi xe dich,
toan bo khung hinh se "thay doi" va nhanh nay se bao dong lien tuc.
Day la mot HAN CHE cua he thong, nen ghi vao bao cao (docs/01_architecture.md muc 6).
"""

from __future__ import annotations

import cv2
import numpy as np


def to_gray(frame_bgr: np.ndarray) -> np.ndarray:
    """Doi anh mau BGR sang anh xam.

    VI SAO: chi can biet do sang thay doi hay khong, khong can mau -> tinh tren 1 kenh
    thay vi 3 kenh, nhanh gap 3 lan. Tier 0 phai re nhat co the.
    """
    return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)


def compute_motion_ratio(
    prev_gray: np.ndarray, curr_gray: np.ndarray, threshold: int = 25
) -> float:
    """Ti le dien tich khung hinh co thay doi so voi khung hinh truoc.

    Args:
        threshold: chenh lech do sang toi thieu (0-255) de coi 1 diem anh la "da thay doi".
            Thap qua -> nhieu cam bien cung tinh la chuyen dong.
            Cao qua -> bo sot chuyen dong nhe (khoi mong).

    Returns:
        So trong khoang 0-1. Vi du 0.05 = 5% dien tich khung hinh da thay doi.

    CAC BUOC:
      1. Tinh do lech tuyet doi giua 2 anh xam (cv2.absdiff)
      2. Nhi phan hoa voi threshold (cv2.threshold) -> mat na trang/den
      3. Dem so diem anh trang / tong so diem anh

    GOI Y NANG CAO (lam sau khi ban da chay duoc phien ban co ban):
      Lam mo nhe truoc khi so sanh (cv2.GaussianBlur) se giam nhieu cam bien dang ky,
      nhat la voi camera dan dung trong dieu kien thieu sang. Thu ca 2 cach roi so sanh
      ket qua, ghi vao docs/04_experiment_log.md.
    """
    diff = cv2.absdiff(prev_gray, curr_gray)
    _, mask = cv2.threshold(diff, threshold, 255, cv2.THRESH_BINARY)
    changed_pixels = cv2.countNonZero(mask)
    total_pixels = mask.shape[0] * mask.shape[1]
    return changed_pixels / total_pixels
