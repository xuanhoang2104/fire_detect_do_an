"""Lam sach nhan YOLO cua bo co bbox ma KHONG sua thu muc raw (Drive dung chung ca nhom).

Nhan sach ghi ra `<labels_clean>/<tap>/<nguon>/<stem anh>.txt`; luc train, `make_img2label` thay ham
`img2label_paths` cua Ultralytics de doc nhan tu day thay vi `.../labels/` canh anh goc.
Anh JPEG bi cut (`jpeg_truncated`) bi loai khoi danh sach: Ultralytics se luu de len file goc trong raw.

Moi dong nhan duoc kiem va sua theo thu tu (ly do ghi vao bao cao):
- `sai_dinh_dang`: khong du 5 cot / khong phai so / NaN
- `lop_la`      : ma lop (sau khi doi theo class_map) khong thuoc {0, 1}
- `ngoai_anh`   : box nam hoan toan ngoai [0, 1]
- `da_clip`     : box tran bien -> cat ve [0, 1] (giu lai)
- `qua_nho`     : canh < `min_px` pixel sau khi clip
- `trung`       : trung box truoc do cung lop (IoU > `dup_iou`)
"""
from __future__ import annotations

import math
import os
from collections import Counter
from pathlib import Path
from typing import Callable, Mapping, Sequence

import yaml

from ..common.boxes import Det, iou
from .regroup_split import source_of

Row = tuple[int, float, float, float, float]  # cls, cx, cy, w, h (chuan hoa)


def clean_rows(lines: Sequence[str], class_map: Mapping[int, int], img_w: int, img_h: int,
               min_px: float = 2.0, dup_iou: float = 0.9) -> tuple[list[Row], Counter]:
    reasons: Counter = Counter()
    kept: list[Det] = []
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        try:
            vals = [float(x) for x in parts[:5]]
        except ValueError:
            vals = []
        if len(parts) < 5 or len(vals) < 5 or not all(math.isfinite(v) for v in vals):
            reasons["sai_dinh_dang"] += 1
            continue
        cls = int(class_map.get(int(vals[0]), int(vals[0])))
        if cls not in (0, 1):
            reasons["lop_la"] += 1
            continue
        cx, cy, w, h = vals[1:]
        x1, y1, x2, y2 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
        if x2 <= 0 or y2 <= 0 or x1 >= 1 or y1 >= 1 or w <= 0 or h <= 0:
            reasons["ngoai_anh"] += 1
            continue
        c = (max(0.0, x1), max(0.0, y1), min(1.0, x2), min(1.0, y2))
        if c != (x1, y1, x2, y2):
            reasons["da_clip"] += 1
        if (c[2] - c[0]) * img_w < min_px or (c[3] - c[1]) * img_h < min_px:
            reasons["qua_nho"] += 1
            continue
        d = Det(cls, *c)
        if any(k.cls == cls and iou(k, d) > dup_iou for k in kept):
            reasons["trung"] += 1
            continue
        kept.append(d)
    rows = [(d.cls, (d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, d.x2 - d.x1, d.y2 - d.y1) for d in kept]
    return rows, reasons


def write_rows(path: Path, rows: Sequence[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(f"{c} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n" for c, cx, cy, w, h in rows)
    path.write_text(text, encoding="utf-8")


def label_key(img: str | Path) -> tuple[str, str]:
    """(nguon, ten nhan duy nhat) tu duong dan anh.

    Ten file KHONG du duy nhat (DeepQuest: Fire/image_1.jpg va Neutral/image_1.jpg) -> dung duong dan
    tuong doi sau moc `raw/<nguon>/` (hoac `frames/` cho khung trich tu video), noi bang "__".
    """
    parts = Path(img).with_suffix("").parts
    low = [p.lower() for p in parts]
    for anchor in ("raw", "frames", "aug"):  # aug: anh sinh ra (work/aug/<bo>/...), vd che khuat nhan tao
        if anchor in low:
            i = len(low) - 1 - low[::-1].index(anchor)
            rel = parts[i + 1:]
            if anchor == "frames":
                return "frames", "__".join(rel)
            if len(rel) >= 2:
                return (f"aug_{rel[0]}" if anchor == "aug" else rel[0]), "__".join(rel[1:])
    return source_of(Path(img)), "__".join(parts[-3:])


def clean_label_path(img: str | Path, clean_root: str | Path, split: str) -> Path:
    """`<clean_root>/<tap>/<nguon>/<duong dan tuong doi>.txt` — tach theo tap de file cache nhan cua
    Ultralytics (`<thu muc nhan>.cache`) cua train va valid khong de nhau."""
    source, name = label_key(img)
    return Path(clean_root) / split / source / f"{name}.txt"


def norm_key(p: str | Path) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def split_map(data_yaml: str | Path) -> dict[str, str]:
    """{anh: tap} doc tu cac file danh sach trong data.yaml (train/val/test)."""
    d = yaml.safe_load(Path(data_yaml).read_text(encoding="utf-8"))
    base = Path(d.get("path", Path(data_yaml).parent))
    out = {}
    for key, split in (("train", "train"), ("val", "valid"), ("test", "test")):
        lst = base / d[key] if key in d else None
        if lst and lst.exists():
            out.update({norm_key(l): split for l in lst.read_text(encoding="utf-8").splitlines() if l})
    return out


def label_finder(data_yaml: str | Path) -> Callable[[str | Path], Path] | None:
    """Ham anh -> file nhan sach, neu data.yaml co khoa `labels_clean`; nguoc lai None."""
    d = yaml.safe_load(Path(data_yaml).read_text(encoding="utf-8"))
    root = d.get("labels_clean")
    if not root:
        return None
    splits = split_map(data_yaml)
    return lambda p: clean_label_path(p, root, splits[norm_key(p)])


def make_img2label(find: Callable[[str | Path], Path], original: Callable) -> Callable:
    """Ham thay `ultralytics.data.dataset.img2label_paths`. Mask (label_dir khac 'labels') giu nguyen."""
    def img2label_paths(img_paths, label_dir: str = "labels", suffix: str = ".txt"):
        if label_dir != "labels" or suffix != ".txt":
            return original(img_paths, label_dir=label_dir, suffix=suffix)
        return [str(find(p)) for p in img_paths]
    return img2label_paths


def jpeg_truncated(path: str | Path) -> bool:
    """JPEG thieu marker ket thuc FFD9. Ultralytics se "sua" bang cach LUU DE len file goc -> phai loai truoc."""
    if Path(path).suffix.lower() not in (".jpg", ".jpeg"):
        return False
    with open(path, "rb") as f:
        f.seek(-2, os.SEEK_END)
        return f.read() != b"\xff\xd9"
