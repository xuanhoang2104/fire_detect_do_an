"""Chuyen anh mau sang anh xam, GIU NGUYEN nhan - du lieu gia lap che do hong ngoai ban dem.

Camera EZVIZ CS-H1c ban dem tra ve anh xam (3 kenh gan bang nhau, channel_gap ~2.5). Model YOLO
hien tai chi hoc anh mau nen gan nhu mu ban dem (ti le bat duoc 0.240 so voi 0.910 ban ngay).
Bien doi o muc diem anh khong xe dich vat the -> bbox giu nguyen, khong can gan nhan lai.

Anh ghi ra 1 kenh (nhe hon). Ultralytics doc bang cv2.imread mac dinh (IMREAD_COLOR) nen tu
nhan thanh 3 kenh bang nhau - dung dang anh camera tra ve ban dem.

Spec: docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

IMAGE_EXTS = (".jpg", ".jpeg", ".png")
GRAY_PREFIX = "gray__"

# (anh BGR goc, noi dung file nhan "" neu khong co, ten file anh) -> anh ghi ra
Transform = Callable[[np.ndarray, str, str], np.ndarray]


Progress = Callable[[int, int], None]  # (so anh da xu ly, tong so anh)


def convert_split_to_gray(src_split: Path, dst_split: Path, overwrite: bool = False,
                          progress: Progress | None = None, progress_every: int = 500) -> dict[str, int]:
    """src_split/{images,labels} -> dst_split/{images,labels} dang xam, tien to GRAY_PREFIX."""
    return convert_split(src_split, dst_split, GRAY_PREFIX,
                         lambda image, _label, _name: cv2.cvtColor(image, cv2.COLOR_BGR2GRAY),
                         overwrite, progress, progress_every)


def convert_split(src_split: Path, dst_split: Path, prefix: str, transform: Transform,
                  overwrite: bool = False, progress: Progress | None = None,
                  progress_every: int = 500) -> dict[str, int]:
    """Bien doi tung anh cua 1 tap, chep nguyen nhan, moi file them tien to `prefix`.

    Anh khong co nhan (anh nen) thi cung khong tao nhan o dich - giu dung y nghia "anh nen".
    Anh doc khong duoc (hong) bi dem vao "failed" thay vi dung ca qua trinh 30 phut.
    `progress(da_xu_ly, tong)` duoc goi moi `progress_every` anh va o anh cuoi.
    """
    src_images, src_labels = src_split / "images", src_split / "labels"
    dst_images, dst_labels = dst_split / "images", dst_split / "labels"
    dst_images.mkdir(parents=True, exist_ok=True)
    dst_labels.mkdir(parents=True, exist_ok=True)

    counts = {"converted": 0, "skipped": 0, "failed": 0, "labels": 0}
    images = [p for p in sorted(src_images.iterdir()) if p.suffix.lower() in IMAGE_EXTS]
    for i, img_path in enumerate(images, start=1):
        if progress and (i % progress_every == 0 or i == len(images)):
            progress(i, len(images))
        out_img = dst_images / f"{prefix}{img_path.name}"
        if out_img.exists() and not overwrite:
            counts["skipped"] += 1
            continue

        image = cv2.imread(str(img_path))
        if image is None:
            counts["failed"] += 1
            continue

        # Chep nhan TRUOC khi ghi anh: neu bi ngat giua chung thi anh chua co -> lan chay sau lam lai ca 2
        src_label = src_labels / f"{img_path.stem}.txt"
        dst_label = dst_labels / f"{prefix}{img_path.stem}.txt"
        label_text = ""
        if src_label.exists():
            label_text = src_label.read_text(encoding="utf-8")
            shutil.copyfile(src_label, dst_label)

        if not cv2.imwrite(str(out_img), transform(image, label_text, img_path.name)):
            dst_label.unlink(missing_ok=True)  # khong de lai nhan ma khong co anh
            counts["failed"] += 1
            continue
        counts["converted"] += 1
        counts["labels"] += src_label.exists()
    return counts
