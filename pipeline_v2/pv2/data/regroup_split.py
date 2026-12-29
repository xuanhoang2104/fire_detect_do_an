"""Chia lai tap co nhan: tach valid rieng cho D-Fire theo cum anh gan trung.

Van de (docs/04): D-Fire chiem 68% tap test nhung khong co tap valid, nen checkpoint "tot nhat"
duoc chon ma khong he nhin kieu anh D-Fire -> recall(fire) D-Fire chi 0,623. Lay 15% train
D-Fire lam valid **theo cum pHash** (khung gan giong nhau di cung nhau) de khong tao ro ri moi.

Khong copy anh: sinh file danh sach `train.txt / valid.txt / test.txt` + `data.yaml`.
Ultralytics nhan danh sach duong dan anh va tu suy ra nhan bang cach doi `/images/` -> `/labels/`.
"""
from __future__ import annotations

import random
from collections import defaultdict
from pathlib import Path
from typing import Mapping, Sequence

import yaml

from .ingest_videos import IMAGE_EXTS
from .phash import group_near_duplicates, hamming, phash_file


def list_images(split_dir: Path) -> list[Path]:
    img_dir = split_dir / "images"
    return sorted(p for p in img_dir.glob("*") if p.suffix.lower() in IMAGE_EXTS) if img_dir.exists() else []


def source_of(path: Path) -> str:
    """Ten nguon cua anh.

    - Tap gop boi `merge.py` cu: tien to 'dfire__xxx.jpg' -> 'dfire'.
    - Doc tai cho (pipeline_real): thu muc ngay duoi `raw/` -> '.../raw/home_fire/images/x.jpg' -> 'home_fire'.
    """
    if "__" in path.stem:
        return path.stem.split("__", 1)[0]
    parts = [p.lower() for p in Path(path).parts]
    if "raw" in parts:
        i = len(parts) - 1 - parts[::-1].index("raw")
        if i + 1 < len(parts):
            return Path(path).parts[i + 1]
    return "unknown"


def carve_grouped_valid(images: Sequence[Path], fraction: float, seed: int = 42,
                        max_dist: int = 6, known: Mapping[Path, int] | None = None) -> tuple[list[Path], list[Path]]:
    """Tach `fraction` so anh thanh valid, giu nguyen cum gan trung. Tra ve (train, valid).

    `known`: pHash da tinh san (tranh doc lai anh tu Google Drive).
    """
    hashes, kept = [], []
    for p in images:
        h = known[p] if known is not None and p in known else phash_file(p)
        if h is not None:
            hashes.append(h)
            kept.append(p)
    groups = group_near_duplicates(hashes, max_dist=max_dist)
    members: dict[int, list[Path]] = defaultdict(list)
    for g, p in zip(groups, kept):
        members[g].append(p)
    group_ids = sorted(members)
    random.Random(seed).shuffle(group_ids)
    target = int(round(fraction * len(kept)))
    valid, train = [], []
    for g in group_ids:
        (valid if len(valid) < target else train).extend(members[g])
    return sorted(train), sorted(valid)


def cross_split_near_dups(a: Sequence[Path], b: Sequence[Path], max_dist: int = 4) -> int:
    """So anh trong `b` co anh gan trung trong `a` — chi so ro ri giua 2 tap (vd train vs test)."""
    ha = [h for h in (phash_file(p) for p in a) if h is not None]
    hb = [h for h in (phash_file(p) for p in b) if h is not None]
    groups = group_near_duplicates(ha + hb, max_dist=max_dist)
    groups_a = set(groups[:len(ha)])
    return sum(1 for g in groups[len(ha):] if g in groups_a)


def build_lists(dataset_root: str | Path, out_dir: str | Path, *, carve_sources: Sequence[str] = ("dfire",),
                fraction: float = 0.15, seed: int = 42, max_dist: int = 6,
                extra_train: Sequence[Path] = (), names: Sequence[str] = ("fire", "smoke")) -> Path:
    """Sinh danh sach + data.yaml. `extra_train`: anh bo sung (nhan gia, gia-IR) them vao train."""
    root = Path(dataset_root)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    train = list_images(root / "train")
    valid = list_images(root / "valid")
    test = list_images(root / "test")

    has_valid = {source_of(p) for p in valid}
    for src in carve_sources:
        if src in has_valid:
            continue  # nguon da co valid rieng thi giu nguyen split goc
        src_train = [p for p in train if source_of(p) == src]
        if not src_train:
            continue
        keep, moved = carve_grouped_valid(src_train, fraction, seed, max_dist)
        moved_set = set(moved)
        train = [p for p in train if p not in moved_set]
        valid += moved
        print(f"[regroup] {src}: {len(moved)} anh train -> valid ({len(keep)} con lai o train)")

    train += list(extra_train)
    lists = {"train": train, "valid": valid, "test": test}
    for name, paths in lists.items():
        (out / f"{name}.txt").write_text("\n".join(str(Path(p).resolve()) for p in paths) + "\n",
                                         encoding="utf-8")
    data_yaml = out / "data.yaml"
    data_yaml.write_text(yaml.safe_dump({
        "path": str(out.resolve()),
        "train": "train.txt", "val": "valid.txt", "test": "test.txt",
        "names": {i: n for i, n in enumerate(names)},
    }, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return data_yaml
