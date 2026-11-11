"""Khao sat dataset: dem anh, dem nhan, ve thu bbox de kiem tra bang mat.

BUOC: 1  (viec dau tien cham vao du lieu)
CHAY QUA: scripts/inspect_dataset.py

VI SAO QUAN TRONG: data.yaml cua Indoor Fire Smoke ghi names: ['0','1'] - khong noi
lop nao la lua, lop nao la khoi. Phai tu ve bbox len anh, nhin bang mat de xac dinh.
Map sai o day thi model hoc nguoc nhan, moi ket qua ve sau deu vo nghia.

DINH DANG NHAN YOLO (moi dong 1 doi tuong, toa do da chuan hoa ve 0-1):
    <class_id> <x_tam> <y_tam> <chieu_rong> <chieu_cao>
    0 0.512 0.334 0.201 0.150
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class DatasetStats:
    """Ket qua khao sat 1 split (train/valid/test) cua 1 dataset."""

    split: str
    num_images: int
    num_labels: int                 # so file .txt
    num_boxes_per_class: dict[int, int]
    images_without_label: list[str]  # anh khong co file nhan -> can xu ly
    empty_labels: list[str]          # file nhan rong -> anh nen (background), khong hẳn la loi


def scan_split(images_dir: Path, labels_dir: Path, split_name: str) -> DatasetStats:
    """Duyet 1 thu muc split, dem anh/nhan/box va tim cac truong hop bat thuong.

    Can phat hien duoc:
      - Anh co nhung thieu file nhan (co the dataset loi, hoac co y de lam anh nen)
      - File nhan co nhung thieu anh (rac, bo qua)
      - File nhan rong (anh nen - hop le)
      - class_id la (vi du xuat hien id = 2 trong khi chi khai bao 2 lop)

    GOI Y: dung Path.glob("*.jpg") va glob("*.png"); ghep cap anh-nhan qua Path.stem.
    """
    raise NotImplementedError("TODO Buoc 1: dem anh va nhan")


def draw_boxes_on_image(image_path: Path, label_path: Path, class_names: list[str]):
    """Ve bbox tu file nhan len anh, tra ve anh da ve (de hien thi hoac luu ra file).

    ⚠️ Toa do trong file nhan la TAM + KICH THUOC da chuan hoa (0-1).
    Muon ve bang OpenCV phai doi sang goc trai-tren va goc phai-duoi tinh bang pixel:
        x1 = (x_tam - chieu_rong / 2) * chieu_rong_anh
        y1 = (y_tam - chieu_cao  / 2) * chieu_cao_anh
        ... tuong tu cho x2, y2

    Nho ve ca ten lop len anh, neu khong se khong biet box nao la fire box nao la smoke.

    Day chinh la cong cu de tra loi cau hoi "lop 0 la lua hay khoi?".
    """
    raise NotImplementedError("TODO Buoc 1: ve bbox de kiem tra bang mat")


def check_split_leakage(split_dirs: dict[str, Path]) -> dict[str, list[str]]:
    """Kiem tra 1 anh co bi nam o 2 split khac nhau khong (ro ri du lieu ranh gioi ten file).

    Args:
        split_dirs: {"train": Path(...), "valid": Path(...), "test": Path(...)}
            Moi Path tro toi thu muc images/ (hoac thu muc chua anh) cua split do.

    Returns:
        {"train&test": [ten file trung], ...} - chi chua cac cap co giao nhau, rong la tot.

    ⚠️ HAM NAY CHI PHAT HIEN DUOC TRUNG TEN FILE TUYET DOI (hoac trung stem sau khi
    da bo tien to nguon). No KHONG phat hien duoc "anh gan giong het nhau nhung khac
    ten file" - vi du 2 khung hinh lien tiep cat tu cung 1 video, ten file khac nhau
    nhung noi dung gan nhu trung nhau. Loai ro ri do can image hashing (vi du thu vien
    `imagehash`) hoac metadata video goc - ca hai deu khong co san voi 3 dataset dang
    dung (da kiem tra ten file, khong tim duoc ID video dang tin cay). Day la HAN CHE
    da biet, ghi vao bao cao thay vi tu nhan la "khong ro ri gi ca" khi ham nay tra ve rong.
    """
    stems_by_split: dict[str, set[str]] = {}
    for split_name, images_dir in split_dirs.items():
        if not images_dir.exists():
            stems_by_split[split_name] = set()
            continue
        stems_by_split[split_name] = {p.stem for p in images_dir.iterdir() if p.is_file()}

    result: dict[str, list[str]] = {}
    split_names = sorted(stems_by_split)
    for i, a in enumerate(split_names):
        for b in split_names[i + 1 :]:
            overlap = sorted(stems_by_split[a] & stems_by_split[b])
            if overlap:
                result[f"{a}&{b}"] = overlap
    return result
