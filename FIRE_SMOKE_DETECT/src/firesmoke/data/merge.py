"""Gop nhieu nguon da chuyen doi (data/interim/<nguon>/...) thanh 1 dataset duy nhat.

BUOC: 2
CHAY QUA: scripts/prepare_data.py

Chuan hoa ten split ve he thong nhat {"train", "valid", "test"} - moi nguon dat ten khac
nhau (home_fire dung "val", indoor_fire_smoke dung "valid", dfire khong co val chut nao).
Them tien to ten nguon vao moi file de tranh ghi de khi nhieu nguon co cung ten anh
(vi du nhieu bo deu co anh "000001.jpg").
"""

from __future__ import annotations

import shutil
from pathlib import Path

# Nhieu ten split khac nhau -> 1 ten thong nhat. Nguon nao dung ten khong co trong day
# se bi bo qua kem canh bao (tranh am tham mat du lieu vi go nham ten split).
SPLIT_ALIASES = {"train": "train", "valid": "valid", "val": "valid", "test": "test"}


def merge_sources(source_names: list[str], interim_root: Path, out_root: Path) -> dict[str, int]:
    """Gop data/interim/<nguon>/<split_goc>/... vao out_root/<split_chuan>/{images,labels}/.

    ⚠️ KHONG xao tron lai ti le train/valid/test o buoc nay - giu nguyen split ma tung
    nguon da tu chia (vd D-Fire chi dong gop cho train/test, khong co val). Ly do: khong
    co metadata dang tin cay de gom nhom anh theo video goc (da kiem tra ten file ca 3
    nguon, khong tim duoc ID video) - neu xao tron lai tu dau bang random shuffle thi
    ro ri du lieu (frame lien tiep cung video roi vao ca train lan test) se te hon la
    giu nguyen split goc cua tac gia dataset. Xem docs/02_dataset_protocol.md muc rui ro
    ro ri du lieu de biet chi tiet quyet dinh nay.

    Returns:
        Thong ke {"<nguon>/<split_chuan>": so_anh_da_gop} - dung de doi chieu voi so lieu
        da dem o Buoc 1, phat hien ngay neu co nguon bi bo sot hoac gop thieu.
    """
    counts: dict[str, int] = {}

    for source_name in source_names:
        source_dir = interim_root / source_name
        if not source_dir.exists():
            print(f"[bo qua] {source_name}: chua convert (khong thay {source_dir}) - chay convert_source() truoc")
            continue

        for split_dir in sorted(p for p in source_dir.iterdir() if p.is_dir()):
            unified_split = SPLIT_ALIASES.get(split_dir.name)
            if unified_split is None:
                print(f"[canh bao] {source_name}: ten split la '{split_dir.name}' khong nhan dien duoc - bo qua")
                continue

            images_dir = split_dir / "images"
            labels_dir = split_dir / "labels"
            out_images_dir = out_root / unified_split / "images"
            out_labels_dir = out_root / unified_split / "labels"
            out_images_dir.mkdir(parents=True, exist_ok=True)
            out_labels_dir.mkdir(parents=True, exist_ok=True)

            n = 0
            for image_path in sorted(images_dir.iterdir()):
                label_path = labels_dir / f"{image_path.stem}.txt"
                if not label_path.exists():
                    continue
                # Tien to ten nguon: tranh trung ten file giua cac nguon, va sau nay
                # nhin ten file la biet ngay anh sai den tu nguon nao khi phan tich loi.
                new_stem = f"{source_name}__{image_path.stem}"
                shutil.copy2(image_path, out_images_dir / f"{new_stem}{image_path.suffix}")
                shutil.copy2(label_path, out_labels_dir / f"{new_stem}.txt")
                n += 1

            counts[f"{source_name}/{unified_split}"] = n

    return counts


def add_background_images(hard_negative_dir: Path, out_root: Path, split: str) -> int:
    """Them anh nen "khong co gi ca" (phong trong, tuong, do dac) vao 1 split cua YOLO.

    ⚠️ KHONG duoc truyen thu muc data/hard_negatives/<category> (nhang, den LED, nang rem,
    khoi bep, hoi nuoc) vao ham nay. Da xac dinh trong docs/02_dataset_protocol.md muc 4b:
    Zenodo va Home-fire gan nhan "smoke" cho chinh cac hien tuong nay (khoi nhang, hoi nuoc
    may phun suong). Neu video tu quay cua ban lai gan nhan RONG cho cung hien tuong do,
    YOLO nhan 2 tin hieu nguoc nhau tren cung 1 thu -> hoc kem ca 2 phia (bo sot khoi that,
    van bao nham nhang).

    Video hard_negative CHI dung cho danh gia toan pipeline (Tier 0+1+2), khong dua vao
    train YOLO. Xem "Luong xu ly dung":
        data/hard_negatives/<category>/*.mp4 (video tho, KHONG tach frame)
            -> gan nhan Safe/Suspicious/Danger theo doan 5s vao data/eval/manifest.csv
               (cot: video_path, start_sec, end_sec, level, category - xem muc 6)
            -> scripts/evaluate.py --manifest data/eval/manifest.csv (Buoc 10)
               chay video tho thang qua pipeline (RtspClient nhan duoc file video lam
               source) -> bang FPR theo tung loai nhieu.

    Ham nay chi nen dung khi ban CO anh that su khong chua doi tuong gi (vi du chup them
    canh phong khach trong, tuong trang) de tang da dang anh nen cho YOLO - khac hoan toan
    voi muc dich cua cac video hard_negative.

    Doc moi anh (.jpg/.png) truc tiep trong hard_negative_dir (khong de quy vao thu muc
    con) va ghi 1 file nhan rong tuong ung.

    ⚠️ Ultralytics khuyen nghi anh nen chiem khoang 0-10% tap train. Qua nhieu se lam
    model "nhut nhat", bo sot lua that - tu thu nghiem ti le va ghi vao docs/04_experiment_log.md.

    Returns:
        So anh nen da them.
    """
    if not hard_negative_dir.exists():
        return 0

    out_images_dir = out_root / split / "images"
    out_labels_dir = out_root / split / "labels"
    out_images_dir.mkdir(parents=True, exist_ok=True)
    out_labels_dir.mkdir(parents=True, exist_ok=True)

    n = 0
    for image_path in sorted(hard_negative_dir.glob("*")):
        if image_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        new_stem = f"{hard_negative_dir.name}__{image_path.stem}"
        shutil.copy2(image_path, out_images_dir / f"{new_stem}{image_path.suffix}")
        (out_labels_dir / f"{new_stem}.txt").write_text("", encoding="utf-8")
        n += 1

    return n
