"""Du lieu hong ngoai that + gop danh sach anh de train YOLO ban dem.

Ba viec:
  1. Nhap nhan da gan tren Roboflow ve DATA/interim/night_draft/labels (Roboflow doi ten file
     khi xuat, co the resize anh, co the doi thu tu lop - kiem tra het truoc khi ghi).
  2. Anh hong ngoai that (trich tu 4 video bang extract_frames.py): kiem tra nhan, chia THEO
     VIDEO (khong theo khung), thong ke.
  3. Gop anh mau + anh xam + anh hong ngoai thanh file danh sach .txt cho Ultralytics.

Vi sao dung file .txt thay vi thu muc: can LAP LAI anh hong ngoai that (~196 anh chi chiem 0.4%
tap train neu khong lap). Ultralytics giu nguyen cac dong lap trong .txt (da kiem chung: 4 dong,
a.jpg lap 3 lan -> dataset 4 mau) nen lap duoc ma khong phai copy file.

Spec: docs/superpowers/specs/2026-09-29-night-ir-pipeline-design.md
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import cv2
import numpy as np
import yaml

IMAGE_EXTS = (".jpg", ".jpeg", ".png")
CLASS_NAMES = {0: "fire", 1: "smoke"}
FRAME_SEPARATOR = "_f"  # extract_frames.py dat ten anh: <ten_video>_f<chi_so_khung 6 chu so>.jpg
# Roboflow xuat: <ten_goc>_jpg.rf.<ma bam>.jpg
ROBOFLOW_SUFFIX = re.compile(r"_(jpe?g|png)\.rf\.[0-9A-Za-z]+$", re.IGNORECASE)


def list_images(images_dir: Path) -> list[Path]:
    return sorted(p for p in images_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)


def label_path_for(image_path: Path) -> Path:
    """Cung quy tac voi Ultralytics (img2label_paths): thu muc 'images' CUOI CUNG -> 'labels'."""
    parts = list(image_path.parts)
    idx = len(parts) - 1 - parts[::-1].index("images")
    parts[idx] = "labels"
    return Path(*parts).with_suffix(".txt")


def _label_errors(text: str, name: str) -> list[str]:
    errors: list[str] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        fields = line.split()
        if not fields:
            continue
        where = f"{name}:{line_no}"
        if len(fields) != 5:
            errors.append(f"{where}: can 5 so, dang co {len(fields)}")
            continue
        try:
            values = [float(v) for v in fields]
        except ValueError:
            errors.append(f"{where}: co gia tri khong phai so")
            continue
        if values[0] not in (0.0, 1.0):
            errors.append(f"{where}: lop '{fields[0]}' khong hop le (chi 0=fire, 1=smoke)")
            continue
        if not all(0.0 <= v <= 1.0 for v in values[1:]):
            errors.append(f"{where}: toa do nam ngoai khoang [0, 1]")
    return errors


def validate_label_file(path: Path) -> list[str]:
    """Tra ve danh sach loi (rong = hop le). Moi dong: <lop 0|1> <x> <y> <w> <h>, toa do trong [0, 1]."""
    return _label_errors(path.read_text(encoding="utf-8"), path.name)


def label_stats(label_files: list[Path]) -> dict[str, int]:
    """Dem box fire/smoke va file rong. Goi SAU validate_label_file (gia dinh nhan hop le)."""
    stats = {"files": 0, "fire": 0, "smoke": 0, "empty": 0}
    for path in label_files:
        stats["files"] += 1
        rows = [line.split() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows:
            stats["empty"] += 1
        for row in rows:
            stats[CLASS_NAMES[int(float(row[0]))]] += 1
    return stats


def video_id_of(image_path: Path) -> str:
    stem = image_path.stem
    if FRAME_SEPARATOR not in stem:
        raise ValueError(f"Ten anh khong theo mau <video>_f<khung>: {image_path.name}")
    return stem.rsplit(FRAME_SEPARATOR, 1)[0]


def split_by_video(images: list[Path], test_videos: set[str],
                   valid_videos: set[str]) -> dict[str, list[Path]]:
    """Chia theo VIDEO: moi khung cua 1 video nam tron trong 1 tap.

    Chia theo khung thi khung 101 vao train, khung 102 (gan nhu giong het) vao test -> diem so
    dep gia tao. Video khong nam trong test/valid thi vao train.
    """
    overlap = test_videos & valid_videos
    if overlap:
        raise ValueError(f"Video vua o test vua o valid: {sorted(overlap)}")
    present = {video_id_of(p) for p in images}
    missing = (test_videos | valid_videos) - present
    if missing:
        raise ValueError(f"Khong co anh nao cua video: {sorted(missing)}")

    splits: dict[str, list[Path]] = {"train": [], "valid": [], "test": []}
    for path in images:
        vid = video_id_of(path)
        key = "test" if vid in test_videos else "valid" if vid in valid_videos else "train"
        splits[key].append(path)
    return splits


def count_unreviewed(images_dir: Path, labels_dir: Path, grace_sec: float = 600.0) -> int:
    """So file nhan nghi la CHUA duoc nguoi duyet.

    extract_frames.py ghi xong anh roi ve bbox nhap ngay sau do (vai chuc giay). File nhan nao co
    ngay sua khong muon hon (anh moi nhat + grace_sec) coi nhu chua ai mo ra sua. Chi la uoc
    luong: cong cu gan nhan co the khong ghi lai file khi nguoi duyet khong doi gi.
    """
    newest_image = max(p.stat().st_mtime for p in list_images(images_dir))
    cutoff = newest_image + grace_sec
    return sum(1 for p in labels_dir.glob("*.txt") if p.stat().st_mtime <= cutoff)


def original_stem(roboflow_stem: str) -> str:
    """'record_x_f000005_jpg.rf.3b6c0f' -> 'record_x_f000005'. Ten chua bi doi thi giu nguyen."""
    return ROBOFLOW_SUFFIX.sub("", roboflow_stem)


def polygons_to_bboxes(text: str) -> str:
    """Doi dong da giac '<lop> x1 y1 x2 y2 ...' thanh bbox '<lop> cx cy w h' bao quanh no.

    Roboflow xuat nhan ve bang cong cu da giac / "Find Objects with AI" o dang da giac. Lay
    min/max cac diem = dung cach Ultralytics tu lam (segments2boxes) khi train phat hien vat the.
    Dong khac (bbox 5 so, dong rong, dong hong) giu nguyen de _label_errors bat loi sau.
    """
    out: list[str] = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 7 and len(fields) % 2 == 1:
            try:
                values = [float(v) for v in fields[1:]]
            except ValueError:
                out.append(line)
                continue
            xs, ys = values[0::2], values[1::2]
            x_min, x_max, y_min, y_max = min(xs), max(xs), min(ys), max(ys)
            out.append(f"{fields[0]} {(x_min + x_max) / 2:.6f} {(y_min + y_max) / 2:.6f} "
                       f"{x_max - x_min:.6f} {y_max - y_min:.6f}")
        else:
            out.append(line)
    return "".join(f"{line}\n" for line in out)


def import_roboflow_export(zip_path: Path, images_dir: Path, labels_dir: Path) -> dict[str, int]:
    """Nhap nhan tu file export YOLOv8 cua Roboflow, ghi de nhan nhap trong labels_dir.

    Kiem tra HET truoc, chi ghi khi moi thu hop le - khong bao gio de lai nhan ghi do dang:
      - danh sach lop dung ['fire', 'smoke'] theo dung thu tu (sai thu tu -> lua thanh khoi)
      - moi anh goc co dung 1 anh trong export (thieu = quen Mark Null, Roboflow bo anh khong nhan)
      - kich thuoc anh khong doi (doi = da de Resize trong Preprocessing, bbox khong con khop)
      - moi dong nhan dung dinh dang (dong da giac duoc doi sang bbox truoc - polygons_to_bboxes)
    Anh Roboflow xuat ma khong kem file nhan duoc coi la anh nen (nhan rong).
    """
    expected = {p.stem: p for p in list_images(images_dir)}
    wanted_names = [CLASS_NAMES[i] for i in sorted(CLASS_NAMES)]

    with zipfile.ZipFile(zip_path) as z:
        members = z.namelist()
        member_set = set(members)

        yaml_member = next((m for m in members if m.rsplit("/", 1)[-1] == "data.yaml"), None)
        if yaml_member is None:
            raise ValueError(f"Khong thay data.yaml trong {zip_path.name} - co dung la export YOLOv8?")
        names = yaml.safe_load(z.read(yaml_member))["names"]
        if isinstance(names, dict):
            names = [names[k] for k in sorted(names)]
        if list(names) != wanted_names:
            raise ValueError(f"Danh sach lop trong export la {names}, can dung {wanted_names} "
                             "(sai ten/thu tu lop -> so thu tu lop bi lech)")

        new_labels: dict[str, str] = {}
        errors: list[str] = []
        for member in members:
            parts = member.split("/")
            if len(parts) < 2 or parts[-2] != "images" or Path(parts[-1]).suffix.lower() not in IMAGE_EXTS:
                continue
            rf_stem = Path(parts[-1]).stem
            stem = original_stem(rf_stem)
            if stem in new_labels:
                raise ValueError(f"Anh trung ten goc trong export: {stem} (bi tai len 2 lan?)")
            if stem not in expected:
                raise ValueError(f"Anh la trong export, khong co trong {images_dir}: {parts[-1]}")

            exported = cv2.imdecode(np.frombuffer(z.read(member), np.uint8), cv2.IMREAD_COLOR)
            original = cv2.imread(str(expected[stem]))
            if exported is None or original is None:
                bad = parts[-1] if exported is None else expected[stem].name
                raise ValueError(f"Khong doc duoc anh {bad} (file hong?)")
            if exported.shape[:2] != original.shape[:2]:
                raise ValueError(
                    f"Anh {stem} doi kich thuoc {original.shape[1]}x{original.shape[0]} -> "
                    f"{exported.shape[1]}x{exported.shape[0]}: export da bi Resize. "
                    "Tao lai version KHONG co Preprocessing roi xuat lai.")

            label_member = "/".join(parts[:-2] + ["labels", f"{rf_stem}.txt"])
            text = z.read(label_member).decode("utf-8") if label_member in member_set else ""
            text = polygons_to_bboxes(text)
            errors += _label_errors(text, f"{stem}.txt")
            new_labels[stem] = text

    missing = sorted(set(expected) - set(new_labels))
    if missing:
        raise ValueError(f"Export thieu {len(missing)}/{len(expected)} anh (quen Mark Null?), vd: {missing[:3]}")
    if errors:
        raise ValueError(f"{len(errors)} dong nhan sai dinh dang, vd: {errors[:3]}")

    for stem, text in new_labels.items():
        (labels_dir / f"{stem}.txt").write_text(text, encoding="utf-8", newline="")
    return {"written": len(new_labels), "empty": sum(1 for t in new_labels.values() if not t.strip())}


def read_image_list(list_path: Path) -> list[Path]:
    lines = list_path.read_text(encoding="utf-8").splitlines()
    return [Path(line.strip()) for line in lines if line.strip()]


def write_image_list(list_path: Path, images: list[Path]) -> None:
    """Moi dong 1 duong dan TUYET DOI dang '/' (Ultralytics tu doi ve dau phan cach cua Windows)."""
    list_path.parent.mkdir(parents=True, exist_ok=True)
    list_path.write_text("".join(f"{p.resolve().as_posix()}\n" for p in images), encoding="utf-8")


def build_list(color_images_dir: Path, gray_images_dir: Path, ir_images: list[Path],
               ir_repeat: int) -> list[Path]:
    """Anh mau + anh xam cung tap + anh hong ngoai that lap ir_repeat lan."""
    return list_images(color_images_dir) + list_images(gray_images_dir) + list(ir_images) * ir_repeat


def count_split(root: Path, rel: str) -> tuple[int, int]:
    """(so anh, so anh co nhan) cua 1 tap trong data.yaml - rel la thu muc anh HOAC file .txt.

    Nhanh thu muc giu dung cach dem cu cua train_yolo.preflight_check. Nhanh .txt dem ca dong
    lap (dung bang so mau Ultralytics se train) va bao loi neu co anh khong ton tai.
    """
    target = root / rel
    if target.is_dir():
        labels_dir = target.parent / "labels"
        n_labels = len(list(labels_dir.glob("*.txt"))) if labels_dir.exists() else 0
        return len(list_images(target)), n_labels

    images = read_image_list(target)
    missing = [p for p in images if not p.exists()]
    if missing:
        raise FileNotFoundError(f"{len(missing)} anh trong {target.name} khong ton tai, vd: {missing[0]}")
    return len(images), sum(1 for p in images if label_path_for(p).exists())


def write_data_yaml(path: Path, root: Path, train: str, val: str, test: str) -> None:
    """Sinh data.yaml cho Ultralytics. Ultralytics BAT BUOC co ca 'train' va 'val' (ke ca file
    chi dung de danh gia test) - kiem chung trong ultralytics.data.utils.check_det_dataset."""
    cfg = {
        "path": root.resolve().as_posix(),
        "train": train,
        "val": val,
        "test": test,
        "nc": len(CLASS_NAMES),
        "names": [CLASS_NAMES[i] for i in sorted(CLASS_NAMES)],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
