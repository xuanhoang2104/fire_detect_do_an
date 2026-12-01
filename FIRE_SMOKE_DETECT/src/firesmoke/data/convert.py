"""Chuyen doi nhan cua tung nguon ve he thong nhat.

BUOC: 2
CHAY QUA: scripts/prepare_data.py

VAN DE 1 - MA LOP KHAC NHAU GIUA CAC NGUON:
    indoor_fire_smoke va home_fire: 0=fire, 1=smoke
    dfire: 0=smoke, 1=fire  <-- NGUOC, da xac minh o Buoc 1 (dem so lieu khop README tac gia
                                 + nhin anh co ca 2 lop). Neu khong doi ma, YOLO se hoc lua
                                 thanh khoi va nguoc lai tren toan bo 21.527 anh cua D-Fire.

VAN DE 2 - HAI KIEU TO CHUC THU MUC KHAC NHAU (xem configs/datasets.yaml, truong "layout"):
    split_folders          : <root>/<split>/images/ + <root>/<split>/labels/
                              (indoor_fire_smoke: train/valid/test ; dfire: chi train/test)
    flat_split_in_filename  : <root>/images/ + <root>/labels/, split nam trong TIEN TO ten file
                              (home_fire: train_1.jpg, val_1.jpg, test_1.jpg deu chung 1 thu muc)

Ca hai duoc doc thanh 1 danh sach (split, image_path, label_path) chung, roi xu ly giong nhau.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

from firesmoke.config import PROJECT_ROOT

_IMAGE_EXTS = (".jpg", ".jpeg", ".png")


def _find_image(images_dir: Path, stem: str) -> Path | None:
    for ext in _IMAGE_EXTS:
        candidate = images_dir / f"{stem}{ext}"
        if candidate.exists():
            return candidate
    return None


def _iter_split_folders(root: Path) -> Iterator[tuple[str, Path, Path]]:
    for split_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        images_dir = split_dir / "images"
        labels_dir = split_dir / "labels"
        if not images_dir.exists() or not labels_dir.exists():
            continue
        for label_path in sorted(labels_dir.glob("*.txt")):
            image_path = _find_image(images_dir, label_path.stem)
            if image_path is not None:
                yield split_dir.name, image_path, label_path


def _iter_flat_split_in_filename(root: Path) -> Iterator[tuple[str, Path, Path]]:
    images_dir = root / "images"
    labels_dir = root / "labels"
    for label_path in sorted(labels_dir.glob("*.txt")):
        split = label_path.stem.split("_")[0]
        image_path = _find_image(images_dir, label_path.stem)
        if image_path is not None:
            yield split, image_path, label_path


def resolve_source_root(local_path: str | Path) -> Path:
    """Doi local_path trong configs/datasets.yaml (co the tuong doi) thanh duong dan tuyet doi."""
    root = Path(local_path)
    return root if root.is_absolute() else PROJECT_ROOT / root


def remap_label_file(
    label_path: Path,
    class_map: dict[str, str],
    unified_classes: list[str],
    out_path: Path,
) -> int:
    """Doi class id trong 1 file nhan YOLO sang he thong nhat, ghi ra out_path.

    Args:
        class_map: id goc (dang chuoi, dung key giong trong YAML) -> ten lop thong nhat.
            Vi du dfire: {"0": "smoke", "1": "fire"}.
        unified_classes: thu tu chuan, vi du ["fire", "smoke"] -> fire=0, smoke=1.

    Returns:
        So dong (so box) da ghi ra. File nhan rong (anh nen) van duoc ghi ra rong - hop le.

    Chi doi PHAN TU DAU TIEN cua moi dong (class id). 4 so toa do phia sau giu nguyen van.
    Dong nao co class id khong nam trong class_map thi bi bo qua (lop khong lien quan).
    """
    name_to_new_id = {name: idx for idx, name in enumerate(unified_classes)}

    lines_out: list[str] = []
    for raw_line in label_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        old_id = parts[0]
        class_name = class_map.get(old_id)
        if class_name is None:
            continue
        new_id = name_to_new_id[class_name]
        lines_out.append(" ".join([str(new_id), *parts[1:]]))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(lines_out)
    out_path.write_text(content + ("\n" if content else ""), encoding="utf-8")
    return len(lines_out)


def convert_source(
    source_name: str,
    source_cfg: dict,
    unified_classes: list[str],
    out_root: Path,
) -> dict[str, int]:
    """Chuyen doi toan bo 1 nguon dataset (moi split no co) sang out_root/<source_name>/<split>/.

    Giu nguyen TEN SPLIT GOC cua nguon (vd home_fire dung "val" chu khong phai "valid") -
    viec chuan hoa ten split ve he thong nhat la nhiem vu cua merge.py, khong lam o day,
    de convert.py chi lam dung 1 viec: doi ma lop.

    Returns:
        Thong ke {"train": so_anh, "test": so_anh, ...} de in ra man hinh doi chieu voi
        so lieu da dem thu cong o Buoc 1 (data/README hoac docs/02_dataset_protocol.md).
    """
    root = resolve_source_root(source_cfg["local_path"])
    layout = source_cfg.get("layout", "split_folders")
    class_map = source_cfg["class_map"]

    if not root.exists():
        raise FileNotFoundError(f"Khong tim thay du lieu nguon '{source_name}': {root}")

    pairs = (
        _iter_flat_split_in_filename(root)
        if layout == "flat_split_in_filename"
        else _iter_split_folders(root)
    )

    counts: dict[str, int] = {}
    for split, image_path, label_path in pairs:
        out_images_dir = out_root / source_name / split / "images"
        out_labels_dir = out_root / source_name / split / "labels"
        out_images_dir.mkdir(parents=True, exist_ok=True)

        remap_label_file(label_path, class_map, unified_classes, out_labels_dir / label_path.name)
        shutil.copy2(image_path, out_images_dir / image_path.name)

        counts[split] = counts.get(split, 0) + 1

    return counts
