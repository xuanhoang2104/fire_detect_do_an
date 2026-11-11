"""Ve bbox tu file nhan YOLO (.txt) de len anh, de kiem tra nhan dung/sai bang mat.

    python scripts/visualize_labels.py --dir DATA/interim/night_draft
    python scripts/visualize_labels.py --dir DATA/interim/night_draft --out-dir DATA/interim/night_draft/preview

VI SAO CAN FILE NAY: sau khi tach frame + gan nhan (extract_frames.py, LabelImg), anh goc va
file .txt toa do la 2 thu tach roi - kho nhin bang mat xem bbox co dung khong. Script nay ve
khung + ten class de len tung anh va luu ra thu muc preview, xem nhanh bang trinh xem anh
thuong (khong can mo LabelImg tung file).

KHONG ghi de anh goc trong images/ - chi tao ban sao co ve bbox trong thu muc preview.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firesmoke.config import PROJECT_ROOT  # noqa: E402

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")
CLASS_NAMES = ["fire", "smoke"]
CLASS_COLORS = [(0, 0, 255), (255, 200, 0)]  # BGR: fire=do, smoke=xanh duong nhat


def parse_yolo_label(label_path: Path) -> list[tuple[int, float, float, float, float]]:
    if not label_path.exists():
        return []
    boxes = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        cls_id = int(parts[0])
        cx, cy, w, h = (float(x) for x in parts[1:5])
        boxes.append((cls_id, cx, cy, w, h))
    return boxes


def draw_boxes(image, boxes: list[tuple[int, float, float, float, float]]):
    h_img, w_img = image.shape[:2]
    for cls_id, cx, cy, w, h in boxes:
        x1 = int((cx - w / 2) * w_img)
        y1 = int((cy - h / 2) * h_img)
        x2 = int((cx + w / 2) * w_img)
        y2 = int((cy + h / 2) * h_img)
        color = CLASS_COLORS[cls_id % len(CLASS_COLORS)]
        name = CLASS_NAMES[cls_id] if cls_id < len(CLASS_NAMES) else str(cls_id)
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        cv2.putText(image, name, (x1, max(0, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, color, 2)
    return image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", required=True,
                        help="Thu muc chua images/ va labels/ (vd DATA/interim/night_draft)")
    parser.add_argument("--out-dir", default=None,
                        help="Thu muc ghi anh da ve bbox (mac dinh <dir>/preview)")
    parser.add_argument("--only-with-box", action="store_true",
                        help="Chi xuat anh co it nhat 1 bbox (bo qua anh nhan rong)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    base_dir = Path(args.dir)
    if not base_dir.is_absolute():
        base_dir = PROJECT_ROOT / base_dir
    images_dir = base_dir / "images"
    labels_dir = base_dir / "labels"
    if not images_dir.exists():
        raise SystemExit(f"Khong tim thay: {images_dir}")

    out_dir = Path(args.out_dir) if args.out_dir else base_dir / "preview"
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    image_paths = sorted(p for p in images_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not image_paths:
        raise SystemExit(f"Khong co anh trong: {images_dir}")

    n_written = 0
    n_empty = 0
    n_missing_label = 0
    for img_path in image_paths:
        label_path = labels_dir / f"{img_path.stem}.txt"
        boxes = parse_yolo_label(label_path)
        if not label_path.exists():
            n_missing_label += 1
        if not boxes:
            n_empty += 1
            if args.only_with_box:
                continue

        image = cv2.imread(str(img_path))
        if image is None:
            print(f"  [bo qua] khong doc duoc: {img_path}")
            continue
        draw_boxes(image, boxes)
        cv2.imwrite(str(out_dir / img_path.name), image)
        n_written += 1

    print(f"Da ve {n_written} anh -> {out_dir.relative_to(PROJECT_ROOT)}")
    print(f"  Anh khong co bbox nao: {n_empty}")
    if n_missing_label:
        print(f"  Anh KHONG co file .txt tuong ung: {n_missing_label}")


if __name__ == "__main__":
    main()
