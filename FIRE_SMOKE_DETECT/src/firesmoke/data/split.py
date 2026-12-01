"""Sinh data.yaml cho Ultralytics + (tuy chon) chia lai train/val/test tu dau.

BUOC: 2
CHAY QUA: scripts/prepare_data.py

⚠️ QUYET DINH THIET KE QUAN TRONG - ĐOC TRUOC KHI DUNG split_dataset():

Ke hoach ban dau la gop het anh cua 3 nguon lai roi CHIA LAI TU DAU theo ti le chung
(70/15/15 trong configs/datasets.yaml). Nhung de lam vay AN TOAN (khong ro ri du lieu),
can biet anh nao cung goc video voi anh nao, de nhet ca nhom vao cung 1 split.

Da kiem tra ten file ca 3 nguon dang dung:
    - indoor_fire_smoke: ten dang Roboflow "xxx_jpg.rf.<hash>.jpg" - hash ngau nhien,
      khong mang thong tin nhom.
    - home_fire: ten dang "train_1.jpg", "test_958.jpg" - so thu tu tuan tu, tai lieu
      tac gia noi anh trich tu ~400 video nhung KHONG cung cap bang anh xa (anh nao
      thuoc video nao).
    - dfire: ten dang "AoF04296.jpg", "PublicDataset00123.jpg" - tien to goi y nguon con
      khac nhau nhung khong phai ID video.

=> KHONG CO METADATA DANG TIN CAY de gom nhom theo video cho ca 3 nguon. Xao tron ngau
nhien tu dau se co nguy co ro ri du lieu (2 khung hinh gan giong het nhau, mot cai roi vao
train, cai kia roi vao test) MA KHONG CO CACH NAO KIEM SOAT.

=> QUYET DINH: prepare_data.py (pipeline mac dinh) GIU NGUYEN split goc cua tung nguon
(qua merge.py) thay vi goi split_dataset() o day. Ly do: tin tuong split cua tac gia goc
(ho co the da xu ly rieng) it rui ro hon la tu tao rui ro moi bang random shuffle khong
kiem soat duoc. Day la HAN CHE CAN NEU RO trong bao cao, khong phai lam ngo.

Ham split_dataset() ben duoi VAN duoc cai dat day du (chuc nang that, khong phai stub) -
dung khi ban co ly do rieng de reshuffle (vi du muon ti le train/val/test dong deu hon
giua cac nguon), nhung KHONG duoc goi mac dinh trong prepare_data.py.
"""

from __future__ import annotations

import random
import shutil
from pathlib import Path

import yaml


def split_dataset(
    merged_root: Path,
    out_root: Path,
    ratios: dict[str, float],
    seed: int,
    group_by_video: bool = False,
) -> dict[str, int]:
    """Chia lai TOAN BO anh trong merged_root (gop tu moi split con) theo ti le moi.

    ⚠️ KHONG duoc goi trong prepare_data.py mac dinh - xem canh bao dau file.

    Args:
        merged_root: thu muc chua cac split hien co (vd data/processed/final/{train,valid,test})
            - se doc TAT CA anh trong do, khong phan biet split cu.
        ratios: vd {"train": 0.7, "val": 0.15, "test": 0.15}
        seed: co dinh de chia lai nhieu lan van ra cung 1 ket qua (tai lap duoc)
        group_by_video: PHAI la False. True se bao loi ro rang thay vi am tham chay sai,
            vi khong co quy tac nhan dien nhom video dang tin cay cho du lieu hien co.

    Returns:
        So anh moi split sau khi chia lai.
    """
    if group_by_video:
        raise NotImplementedError(
            "group_by_video=True chua the dung: da kiem tra ten file ca 3 nguon dataset "
            "hien co (indoor_fire_smoke, home_fire, dfire) va khong tim duoc ID video dang "
            "tin cay de gom nhom (xem docstring dau file). Neu can tinh nang nay, phai tu "
            "dinh nghia quy tac nhan dien nhom moi (vd dua vao metadata rieng neu co, hoac "
            "image hashing de phat hien anh gan giong nhau) roi cai dat lai ham nay."
        )

    all_pairs: list[tuple[Path, Path]] = []
    for split_dir in merged_root.iterdir():
        if not split_dir.is_dir():
            continue
        images_dir = split_dir / "images"
        labels_dir = split_dir / "labels"
        if not images_dir.exists():
            continue
        for image_path in images_dir.iterdir():
            label_path = labels_dir / f"{image_path.stem}.txt"
            if label_path.exists():
                all_pairs.append((image_path, label_path))

    if not all_pairs:
        raise SystemExit(f"Khong tim thay anh nao trong {merged_root} de chia lai")

    random.Random(seed).shuffle(all_pairs)

    n = len(all_pairs)
    n_train = int(n * ratios["train"])
    n_val = int(n * ratios.get("val", ratios.get("valid", 0)))

    buckets = {
        "train": all_pairs[:n_train],
        "valid": all_pairs[n_train : n_train + n_val],
        "test": all_pairs[n_train + n_val :],
    }

    counts: dict[str, int] = {}
    for split_name, pairs in buckets.items():
        out_images_dir = out_root / split_name / "images"
        out_labels_dir = out_root / split_name / "labels"
        out_images_dir.mkdir(parents=True, exist_ok=True)
        out_labels_dir.mkdir(parents=True, exist_ok=True)
        for image_path, label_path in pairs:
            shutil.copy2(image_path, out_images_dir / image_path.name)
            shutil.copy2(label_path, out_labels_dir / label_path.name)
        counts[split_name] = len(pairs)

    return counts


def write_data_yaml(out_path: Path, dataset_root: Path, classes: list[str]) -> Path:
    """Sinh file data.yaml chuan Ultralytics tro toi cau truc train/valid/test.

    ⚠️ `path` la duong dan TUYET DOI - duong dan tuong doi rat hay gay loi
    "dataset not found" vi Ultralytics tim tu thu muc lam viec khac voi noi ban dang dung.
    """
    config = {
        "path": str(dataset_root.resolve()),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "nc": len(classes),
        "names": classes,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return out_path
